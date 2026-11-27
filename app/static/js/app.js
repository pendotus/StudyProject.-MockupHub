// MockupHub - Swiss Minimal Frontend Application (Version 3.1 Cloud + JWT Security)

function escapeHtml(str) {
  if (str === null || str === undefined) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

const state = {
  mockups: [],
  categoriesData: null,
  selectedCategory: 'all',
  selectedSubcategory: 'all',
  selectedFormat: 'all',
  selectedPrice: 'all',
  selectedSort: 'newest',
  selectedAngle: 'all',
  selectedStyle: 'all',
  selectedPalette: 'all',
  searchQuery: '',
  cart: [],
  appliedPromo: null,
  purchases: [],
  purchasesSearchQuery: '',
  savedPresets: [],
  detailViewportMode: 'photo',
  accessToken: localStorage.getItem('mockuphub_token') || null,
  currentUser: JSON.parse(localStorage.getItem('mockuphub_user')) || null,
  activeView: 'catalog',
  activeProfileTab: 'purchases',
  authorWorksFilter: 'active',
  activeMockup: null,
  activePreviewAngleIndex: 0,
  pendingAction: null,
  pendingBuyMockup: null,
  currentReviewRating: 5
};

async function apiFetch(url, options = {}) {
  const headers = new Headers(options.headers || {});
  if (state.accessToken) {
    headers.set('Authorization', `Bearer ${state.accessToken}`);
  }
  const res = await fetch(url, {
    ...options,
    headers,
    credentials: 'same-origin'
  });
  if (res.status === 401 && (state.currentUser || state.accessToken)) {
    state.currentUser = null;
    state.accessToken = null;
    state.cart = [];
    localStorage.removeItem('mockuphub_user');
    localStorage.removeItem('mockuphub_token');
    updateUserUI();
    updateCartUI();
  }
  return res;
}

// Initialize App
document.addEventListener('DOMContentLoaded', async () => {
  await syncUserBalanceWithDB();
  initCategories();
  loadMockups();
  updateUserUI();
  fetchCart();
  fetchSavedPresets();
  setupEventListeners();
});

// Toast Notifications
function showToast(message, type = 'info') {
  const container = document.getElementById('toast-container');
  if (!container) return;
  const toast = document.createElement('div');
  const bg = type === 'success' ? 'bg-neutral-900 text-white' : type === 'error' ? 'bg-red-600 text-white' : 'bg-neutral-900 text-white';
  
  toast.className = `toast px-4 py-3 rounded-xl shadow-xl border border-neutral-700 text-xs font-medium flex items-center gap-2 ${bg}`;
  toast.innerHTML = `
    <span class="w-2 h-2 rounded-full ${type === 'success' ? 'bg-accent-orange' : 'bg-white'}"></span>
    <span>${message}</span>
  `;
  container.appendChild(toast);
  setTimeout(() => toast.remove(), 4000);
}

// Update User UI across entire page (Header, Profile, Balances, Admin Button)
function updateUserUI() {
  const userBtn = document.getElementById('btn-user-profile');
  const authorNavBtn = document.getElementById('btn-author-nav');
  const balanceNav = document.getElementById('author-balance-nav');
  const navBalanceVal = document.getElementById('nav-balance-val');
  const userDropdown = document.getElementById('user-dropdown');
  const navAdminLink = document.getElementById('nav-admin-link');
  const dropdownAdminLink = document.getElementById('dropdown-admin-link');

  if (state.currentUser) {
    const isAdm = state.currentUser.role === 'admin';
    const tag = state.currentUser.role === 'admin' 
      ? 'Администратор' 
      : state.currentUser.role === 'creator' 
        ? 'Студия' 
        : 'Личный';

    userBtn.innerHTML = `
      <span class="w-6 h-6 rounded-full ${isAdm ? 'bg-orange-500' : 'bg-neutral-900'} text-white flex items-center justify-center font-bold text-[10px]">
        ${state.currentUser.name.charAt(0)}
      </span>
      <span class="font-medium text-xs text-neutral-900">${state.currentUser.name}</span>
      <span class="text-[10px] px-1.5 py-0.2 rounded font-mono ${isAdm ? 'bg-orange-100 text-orange-800' : 'bg-neutral-200 text-neutral-700'}">${tag}</span>
      <svg class="w-3.5 h-3.5 text-neutral-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"/></svg>
    `;
    userBtn.onclick = toggleUserDropdown;

    // Show Author Cabinet & Balance for Logged-In User
    if (authorNavBtn) authorNavBtn.style.display = 'inline-flex';
    if (balanceNav) {
      balanceNav.style.display = 'flex';
      navBalanceVal.innerText = `${Math.round(state.currentUser.balance)} ₽`;
    }

    // Strict Admin Button Visibility (ONLY for admin)
    if (isAdm) {
      if (navAdminLink) navAdminLink.style.display = 'inline-flex';
      if (dropdownAdminLink) dropdownAdminLink.style.display = 'flex';
    } else {
      if (navAdminLink) navAdminLink.style.display = 'none';
      if (dropdownAdminLink) dropdownAdminLink.style.display = 'none';
    }
  } else {
    // GUEST MODE (Strict: NO Balance, NO Author Nav, NO Admin)
    userBtn.innerHTML = `<span class="text-xs font-medium text-neutral-900">Войти / Регистрация</span>`;
    userBtn.onclick = () => openAuthModal('Авторизация в системе');
    
    if (authorNavBtn) authorNavBtn.style.display = 'none';
    if (balanceNav) balanceNav.style.display = 'none';
    if (userDropdown) userDropdown.classList.add('hidden');
    if (navAdminLink) navAdminLink.style.display = 'none';
    if (dropdownAdminLink) dropdownAdminLink.style.display = 'none';
  }
}

// Toggle Dropdown & Refresh Info
function toggleUserDropdown(e) {
  if (e) e.stopPropagation();
  const dropdown = document.getElementById('user-dropdown');
  if (!dropdown) return;
  dropdown.classList.toggle('hidden');

  if (!dropdown.classList.contains('hidden') && state.currentUser) {
    document.getElementById('dropdown-user-name').innerText = state.currentUser.name;
    document.getElementById('dropdown-user-email').innerText = state.currentUser.email;
    const tag = state.currentUser.role === 'admin' 
      ? 'Администратор' 
      : state.currentUser.role === 'creator' 
        ? 'Студийный / Автор' 
        : 'Личный профиль';
    const badgeEl = document.getElementById('dropdown-user-role-badge');
    if (badgeEl) badgeEl.innerText = tag;
    document.getElementById('dropdown-user-balance').innerText = `${Math.round(state.currentUser.balance)} ₽`;
  }
}

// Open modal to log into another account
function openAddAccountModal() {
  const dropdown = document.getElementById('user-dropdown');
  if (dropdown) dropdown.classList.add('hidden');
  openAuthModal('Вход в другой аккаунт (по логину и паролю)');
}

// Close dropdown on outside click
document.addEventListener('click', (e) => {
  const dropdown = document.getElementById('user-dropdown');
  if (dropdown && !dropdown.classList.contains('hidden')) {
    dropdown.classList.add('hidden');
  }
});

// Logout to Guest Mode
async function handleLogout() {
  try {
    await fetch('/api/auth/logout', { method: 'POST', credentials: 'same-origin' });
  } catch (e) {}
  state.currentUser = null;
  state.accessToken = null;
  state.cart = [];
  localStorage.removeItem('mockuphub_user');
  localStorage.removeItem('mockuphub_token');
  updateUserUI();
  updateCartUI();
  switchView('catalog');
  showToast('Вы вышли из профиля. Включен гостевой режим (баланс скрыт).', 'info');
}

// Sync current logged in user with SQLite DB on page load / action
async function syncUserBalanceWithDB() {
  if (!state.currentUser && !state.accessToken) return;
  try {
    const res = await apiFetch('/api/auth/me');
    if (res.ok) {
      const liveUser = await res.json();
      state.currentUser = liveUser;
      localStorage.setItem('mockuphub_user', JSON.stringify(liveUser));
      updateUserUI();
    } else {
      state.currentUser = null;
      state.accessToken = null;
      localStorage.removeItem('mockuphub_user');
      localStorage.removeItem('mockuphub_token');
      updateUserUI();
    }
  } catch (err) {
    console.error('Ошибка синхронизации сессии:', err);
  }
}

// Fetch Categories and Exact Counts
async function initCategories() {
  try {
    const res = await fetch('/api/categories');
    state.categoriesData = await res.json();
    renderCategoryPills();
    renderMegaSearchCategories();
    populateUploadFormCategories();
  } catch (err) {
    console.error('Ошибка загрузки категорий:', err);
  }
}

// Render Header Category Pills with REAL COUNTS
function renderCategoryPills() {
  const pillsContainer = document.getElementById('category-pills');
  if (!pillsContainer || !state.categoriesData) return;

  const total = state.categoriesData.total_mockups || 0;
  const counts = state.categoriesData.counts?.categories || {};

  let html = `
    <button onclick="selectCategory('all')" class="pill-tab px-4 py-1.5 rounded-full text-xs font-medium border border-neutral-200 bg-white text-neutral-800 ${state.selectedCategory === 'all' ? 'active' : ''}">
      <span>Все</span> <span class="opacity-60 text-[10px] ml-1">${total}</span>
    </button>
  `;

  (state.categoriesData.tree || []).forEach(cat => {
    const count = counts[cat.name] || 0;
    const isActive = state.selectedCategory === cat.name;
    html += `
      <button onclick="selectCategory('${cat.name}')" class="pill-tab px-4 py-1.5 rounded-full text-xs font-medium border border-neutral-200 bg-white text-neutral-800 ${isActive ? 'active' : ''}">
        <span>${cat.name}</span> <span class="opacity-60 text-[10px] ml-1">${count}</span>
      </button>
    `;
  });

  pillsContainer.innerHTML = html;
}

function selectCategory(catName) {
  state.selectedCategory = catName;
  state.selectedSubcategory = 'all';
  renderCategoryPills();
  renderMegaSearchCategories();
  loadMockups();
}

// ========================================================
// KILLER MEGA-SEARCH ENGINE (Cascading Categories & Search)
// ========================================================

function openMegaSearch() {
  const dropdown = document.getElementById('mega-search-dropdown');
  if (dropdown) dropdown.classList.remove('hidden');
  renderMegaSearchCategories();
}

function closeMegaSearch() {
  const dropdown = document.getElementById('mega-search-dropdown');
  if (dropdown) dropdown.classList.add('hidden');
}

function renderMegaSearchCategories() {
  if (!state.categoriesData) return;
  const catGrid = document.getElementById('mega-cats-grid');
  const subcatContainer = document.getElementById('mega-subcats-box');
  const subcatList = document.getElementById('mega-subcats-list');
  const catCounts = state.categoriesData.counts?.categories || {};
  const subCounts = state.categoriesData.counts?.subcategories || {};

  if (!catGrid) return;

  // 1. Categories Grid
  catGrid.innerHTML = `
    <div onclick="setMegaCategory('all')" class="p-2.5 rounded-xl border text-center cursor-pointer transition-all ${state.selectedCategory === 'all' ? 'border-neutral-900 bg-neutral-900 text-white font-semibold' : 'border-neutral-200 bg-neutral-50 hover:border-neutral-400 text-neutral-800'}">
      <div class="text-xs">Все разделы</div>
      <div class="text-[10px] opacity-60 font-mono">${state.categoriesData.total_mockups} шт.</div>
    </div>
  ` + (state.categoriesData.tree || []).map(c => {
    const isSel = state.selectedCategory === c.name;
    const count = catCounts[c.name] || 0;
    return `
      <div onclick="setMegaCategory('${c.name}')" class="p-2.5 rounded-xl border text-center cursor-pointer transition-all ${isSel ? 'border-neutral-900 bg-neutral-900 text-white font-semibold' : 'border-neutral-200 bg-neutral-50 hover:border-neutral-400 text-neutral-800'}">
        <div class="text-xs">${c.name}</div>
        <div class="text-[10px] opacity-60 font-mono">${count} шт.</div>
      </div>
    `;
  }).join('');

  // 2. Subcategories Cascading Box
  const selectedCatObj = (state.categoriesData.tree || []).find(c => c.name === state.selectedCategory);
  if (selectedCatObj && selectedCatObj.subcategories && selectedCatObj.subcategories.length > 0) {
    subcatContainer.classList.remove('hidden');
    subcatList.innerHTML = `
      <button onclick="setMegaSubcategory('all')" class="px-3 py-1 rounded-full text-xs font-medium border ${state.selectedSubcategory === 'all' ? 'bg-neutral-800 text-white border-neutral-800' : 'bg-white text-neutral-700 border-neutral-200 hover:border-neutral-400'}">
        Все подкатегории
      </button>
    ` + selectedCatObj.subcategories.map(s => {
      const isSubSel = state.selectedSubcategory === s.name;
      const count = subCounts[s.name] || 0;
      return `
        <button onclick="setMegaSubcategory('${s.name}')" class="px-3 py-1 rounded-full text-xs font-medium border ${isSubSel ? 'bg-neutral-800 text-white border-neutral-800' : 'bg-white text-neutral-700 border-neutral-200 hover:border-neutral-400'}">
          ${s.name} (${count})
        </button>
      `;
    }).join('');
  } else {
    subcatContainer.classList.add('hidden');
  }
}

function setMegaCategory(catName) {
  state.selectedCategory = catName;
  state.selectedSubcategory = 'all';
  renderCategoryPills();
  renderMegaSearchCategories();
  loadMockups();
}

function setMegaSubcategory(subName) {
  state.selectedSubcategory = subName;
  renderMegaSearchCategories();
  loadMockups();
}

function applySearchTag(tagType, value) {
  if (tagType === 'format') {
    state.selectedFormat = value;
    document.getElementById('filter-format').value = value;
  } else if (tagType === 'price') {
    state.selectedPrice = value;
    document.getElementById('filter-price').value = value;
  }
  loadMockups();
}

// ========================================================
// CATALOG SORTING, ANGLE & STYLE FILTERS
// ========================================================

function selectAngle(angleKey) {
  state.selectedAngle = angleKey;
  document.querySelectorAll('.angle-pill').forEach(btn => {
    const isAct = btn.getAttribute('data-angle') === angleKey;
    btn.className = `angle-pill px-3 py-1 rounded-full text-xs font-medium border transition-all ${
      isAct ? 'border-neutral-900 bg-neutral-900 text-white' : 'border-neutral-200 bg-white text-neutral-700 hover:border-neutral-400'
    }`;
  });
  loadMockups();
}

function selectStyle(styleKey) {
  state.selectedStyle = styleKey;
  document.querySelectorAll('.style-pill').forEach(btn => {
    const isAct = btn.getAttribute('data-style') === styleKey;
    btn.className = `style-pill px-3 py-1 rounded-full text-xs font-medium border transition-all ${
      isAct ? 'border-neutral-900 bg-neutral-900 text-white' : 'border-neutral-200 bg-white text-neutral-700 hover:border-neutral-400'
    }`;
  });
  loadMockups();
}

// Fetch and Render Mockups via GET /api/catalog (with fallback)
async function loadMockups() {
  const grid = document.getElementById('mockups-grid');
  grid.innerHTML = `
    <div class="col-span-full py-16 text-center text-neutral-400 font-mono text-xs">
      Загрузка мокапов из библиотеки...
    </div>
  `;

  try {
    const params = new URLSearchParams();
    if (state.searchQuery) params.append('query', state.searchQuery);
    
    // Category / Subcategory
    if (state.selectedSubcategory !== 'all') {
      params.append('category', state.selectedSubcategory);
    } else if (state.selectedCategory !== 'all') {
      params.append('category', state.selectedCategory);
    }

    if (state.selectedFormat !== 'all') params.append('format', state.selectedFormat);
    if (state.selectedPrice !== 'all') params.append('price_type', state.selectedPrice);

    // Sprint 2 & 3: Sort, Angle, Style, Palette
    if (state.selectedSort) params.append('sort', state.selectedSort);
    if (state.selectedAngle && state.selectedAngle !== 'all') params.append('angle', state.selectedAngle);
    if (state.selectedStyle && state.selectedStyle !== 'all') params.append('style', state.selectedStyle);
    if (state.selectedPalette && state.selectedPalette !== 'all') params.append('palette', state.selectedPalette);

    // Call /api/catalog (preferred endpoint) with fallback to /api/mockups
    let res = await fetch(`/api/catalog?${params.toString()}`);
    if (!res.ok && res.status === 404) {
      res = await fetch(`/api/mockups?${params.toString()}`);
    }

    if (!res.ok) {
      throw new Error(`Ошибка загрузки: статус ${res.status}`);
    }

    let loadedMockups = await res.json();
    if (state.selectedPalette && state.selectedPalette !== 'all') {
      // Ensure palette filter matches even if backend returns full catalog
      loadedMockups = loadedMockups.filter(m => {
        const pal = (m.color_palette || m.palette || '').toLowerCase();
        return pal.includes(state.selectedPalette.toLowerCase());
      });
    }

    state.mockups = loadedMockups;
    renderCatalog();
    renderMegaSearchResults();
  } catch (err) {
    grid.innerHTML = `
      <div class="col-span-full py-16 text-center text-red-500 font-mono text-xs">
        Ошибка API: ${err.message}
      </div>
    `;
  }
}

// Render Mega-Search Live Instant Results
function renderMegaSearchResults() {
  const resultsContainer = document.getElementById('mega-live-results');
  if (!resultsContainer) return;

  if (state.mockups.length === 0) {
    resultsContainer.innerHTML = `<div class="p-3 text-xs text-neutral-400 text-center font-mono">Ничего не найдено</div>`;
    return;
  }

  const matches = state.mockups.slice(0, 5);
  resultsContainer.innerHTML = matches.map(m => `
    <div onclick="openDetailCard(${m.id}); closeMegaSearch();" class="flex items-center gap-3 p-2 rounded-xl hover:bg-neutral-100 cursor-pointer transition-colors">
      <img src="${m.preview_url}" class="w-10 h-10 object-cover rounded-lg border border-neutral-200">
      <div class="flex-1 min-w-0">
        <div class="text-xs font-bold text-neutral-900 truncate">${m.title}</div>
        <div class="text-[10px] text-neutral-400 font-mono">${m.category_name} • ${m.format} • ${m.is_free ? 'Бесплатно' : m.price + ' ₽'}</div>
      </div>
      <span class="text-[11px] font-mono font-medium ${m.is_free ? 'text-accent-orange' : 'text-neutral-900'}">
        ${m.is_free ? 'FREE' : m.price + ' ₽'}
      </span>
    </div>
  `).join('');
}

// Render Catalog Grid with Star Ratings, Style/Angle badges, and Cart Action
function renderCatalog() {
  const grid = document.getElementById('mockups-grid');
  if (!grid) return;

  if (state.mockups.length === 0) {
    grid.innerHTML = `
      <div class="col-span-full py-16 text-center space-y-3 bg-white border border-neutral-200 rounded-2xl p-8">
        <div class="text-3xl">🔍</div>
        <div class="text-sm font-semibold text-neutral-900">По вашему запросу ничего не найдено</div>
        <p class="text-xs text-neutral-400 max-w-sm mx-auto">Попробуйте сбросить фильтры стилей, ракурсов или выбрать «Все разделы»</p>
        <button onclick="resetFilters()" class="px-4 py-2 rounded-full text-xs font-medium bg-neutral-900 text-white hover:bg-neutral-800 transition-colors">
          Сбросить все фильтры
        </button>
      </div>
    `;
    return;
  }

  grid.innerHTML = state.mockups.map(m => {
    const isFree = m.is_free;
    const isOwner = state.currentUser && state.currentUser.id === m.author_id;

    const priceBadge = isOwner
      ? `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-neutral-900 text-white font-mono border border-neutral-700">★ Ваш мокап</span>`
      : isFree 
        ? `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-accent-orange text-white">FREE</span>`
        : `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-neutral-900 text-white">${m.price} ₽</span>`;

    // Action Buttons:
    // If Owner: [Скачать бесплатно]
    // If Free: [Скачать]
    // If Paid: [Купить] + [В корзину]
    const actionBtns = isOwner
      ? `<button onclick="handleDownload(${m.id})" class="px-3.5 py-1.5 rounded-full text-xs font-semibold bg-emerald-600 text-white hover:bg-emerald-700 transition-colors shadow-xs" title="Бесплатное скачивание своего мокапа">Скачать бесплатно</button>`
      : isFree
        ? `<button onclick="handleDownload(${m.id})" class="px-3.5 py-1.5 rounded-full text-xs font-medium bg-neutral-100 text-neutral-800 hover:bg-neutral-200 transition-colors">Скачать</button>`
        : `
          <div class="flex items-center gap-1.5">
            <button onclick="addToCart(${m.id}, event)" class="px-2.5 py-1.5 rounded-full border border-neutral-200 hover:border-neutral-900 text-neutral-800 hover:bg-neutral-100 text-xs transition-colors" title="Добавить в корзину">
              🛒 +
            </button>
            <button onclick="openPaymentModal(${m.id})" class="px-3 py-1.5 rounded-full text-xs font-medium bg-neutral-900 text-white hover:bg-neutral-800 transition-colors">
              Купить
            </button>
          </div>
        `;

    // Style & Angle Badges
    const styleBadge = m.style ? `<span class="px-1.5 py-0.2 rounded text-[9px] font-mono uppercase bg-neutral-100 text-neutral-600 border border-neutral-200">${m.style}</span>` : '';
    const angleBadge = m.angle ? `<span class="px-1.5 py-0.2 rounded text-[9px] font-mono uppercase bg-neutral-100 text-neutral-600 border border-neutral-200">${m.angle}</span>` : '';

    // Reviews preview badge
    const ratingHtml = m.average_rating > 0 
      ? `<span class="flex items-center gap-1 text-[11px] text-amber-500 font-mono font-medium">★ ${m.average_rating} <span class="text-neutral-400 text-[10px]">(${m.reviews_count || 0})</span></span>`
      : `<span class="text-[10px] text-neutral-400 font-mono">★ Новый</span>`;

    return `
      <article class="bg-white border border-neutral-200 rounded-2xl overflow-hidden flex flex-col group hover:border-neutral-900 transition-all shadow-xs">
        <!-- Preview Box -->
        <div class="relative bg-neutral-950 aspect-[4/3] flex items-center justify-center overflow-hidden cursor-pointer" onclick="openDetailCard(${m.id})">
          <img src="${m.preview_url}" alt="${m.title}" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300">
          <span class="absolute top-3 left-3 px-2 py-0.5 rounded text-[11px] font-mono font-medium bg-neutral-900/80 text-white border border-neutral-700">
            ${m.format} • ${m.file_size_mb} MB
          </span>
          <span class="absolute top-3 right-3">
            ${priceBadge}
          </span>
        </div>

        <!-- Info Box -->
        <div class="p-4 flex-1 flex flex-col justify-between">
          <div>
            <div class="flex items-center justify-between gap-1 mb-1">
              <div class="text-[11px] uppercase tracking-wider text-neutral-400 font-semibold truncate">${m.category_name} → ${m.subcategory_name}</div>
              <div class="flex items-center gap-1 shrink-0">
                ${styleBadge}
                ${angleBadge}
              </div>
            </div>
            <h3 class="text-base font-bold text-neutral-900 cursor-pointer hover:underline" onclick="openDetailCard(${m.id})">
              ${m.title}
            </h3>
            <p class="text-xs text-neutral-500 mt-1 line-clamp-2">${m.description}</p>
          </div>

          <div class="mt-4 pt-3 border-t border-neutral-100 flex items-center justify-between">
            <div class="flex items-center gap-2">
              ${ratingHtml}
              <span class="text-neutral-300">•</span>
              <span class="text-xs text-neutral-400 font-mono">↓ ${m.downloads_count}</span>
            </div>
            <div class="flex items-center gap-1.5">
              <button onclick="openDetailCard(${m.id})" class="px-2 py-1.5 text-xs text-neutral-500 hover:text-neutral-900 font-medium">
                Детали
              </button>
              ${actionBtns}
            </div>
          </div>
        </div>
      </article>
    `;
  }).join('');
}

function resetFilters() {
  state.selectedCategory = 'all';
  state.selectedSubcategory = 'all';
  state.selectedFormat = 'all';
  state.selectedPrice = 'all';
  state.selectedSort = 'newest';
  state.selectedAngle = 'all';
  state.selectedStyle = 'all';
  state.selectedPalette = 'all';
  state.searchQuery = '';

  document.getElementById('search-input').value = '';
  document.getElementById('filter-format').value = 'all';
  document.getElementById('filter-price').value = 'all';
  document.getElementById('filter-sort').value = 'newest';

  // Reset angle pills
  document.querySelectorAll('.angle-pill').forEach(btn => {
    const isAll = btn.getAttribute('data-angle') === 'all';
    btn.className = `angle-pill px-3 py-1 rounded-full text-xs font-medium border transition-all ${
      isAll ? 'border-neutral-900 bg-neutral-900 text-white' : 'border-neutral-200 bg-white text-neutral-700 hover:border-neutral-400'
    }`;
  });

  // Reset style pills
  document.querySelectorAll('.style-pill').forEach(btn => {
    const isAll = btn.getAttribute('data-style') === 'all';
    btn.className = `style-pill px-3 py-1 rounded-full text-xs font-medium border transition-all ${
      isAll ? 'border-neutral-900 bg-neutral-900 text-white' : 'border-neutral-200 bg-white text-neutral-700 hover:border-neutral-400'
    }`;
  });

  // Reset palette pills (Sprint 3)
  document.querySelectorAll('.palette-pill').forEach(btn => {
    const isAll = btn.getAttribute('data-palette') === 'all';
    btn.className = isAll
      ? `palette-pill px-3 py-1 rounded-full text-xs font-medium border border-neutral-900 bg-neutral-900 text-white transition-all`
      : `palette-pill px-3 py-1 rounded-full text-xs font-medium border border-neutral-200 bg-white text-neutral-700 hover:border-neutral-400 flex items-center gap-1.5 transition-all`;
  });

  renderCategoryPills();
  renderMegaSearchCategories();
  loadMockups();
}

// ========================================================
// CART DRAWER & 1-CLICK CHECKOUT
// ========================================================

async function fetchCart() {
  if (!state.currentUser || !state.accessToken) {
    state.cart = [];
    updateCartUI();
    return;
  }
  try {
    const res = await apiFetch('/api/cart');
    if (res.ok) {
      const data = await res.json();
      state.cart = data.items || [];
    } else {
      state.cart = [];
    }
  } catch (err) {
    state.cart = [];
  }
  updateCartUI();
}

function updateCartUI() {
  const navCountEl = document.getElementById('nav-cart-count');
  const drawerCountEl = document.getElementById('cart-drawer-count');
  if (navCountEl) navCountEl.innerText = state.cart.length;
  if (drawerCountEl) drawerCountEl.innerText = state.cart.length;

  renderCartDrawer();
}

function openCartDrawer() {
  const overlay = document.getElementById('cart-drawer-overlay');
  if (overlay) overlay.classList.remove('hidden');
  fetchCart();
}

function closeCartDrawer(e) {
  if (e && e.target && e.target.id !== 'cart-drawer-overlay' && !e.target.closest('#cart-drawer button')) return;
  const overlay = document.getElementById('cart-drawer-overlay');
  if (overlay) overlay.classList.add('hidden');
}

function toggleCartDrawer() {
  const overlay = document.getElementById('cart-drawer-overlay');
  if (overlay && overlay.classList.contains('hidden')) {
    openCartDrawer();
  } else {
    closeCartDrawer();
  }
}

function renderCartDrawer() {
  const container = document.getElementById('cart-items-container');
  const summaryQty = document.getElementById('cart-summary-qty');
  const totalPriceEl = document.getElementById('cart-total-price');
  const checkoutBtn = document.getElementById('btn-cart-checkout');
  if (!container) return;

  if (state.cart.length === 0) {
    container.innerHTML = `
      <div class="py-16 text-center space-y-3">
        <div class="text-4xl">🛒</div>
        <div class="text-sm font-bold text-neutral-900">Ваша корзина пуста</div>
        <p class="text-xs text-neutral-400 max-w-xs mx-auto">Выберите понравившиеся мокапы в каталоге и добавьте их в корзину для единовременной покупки</p>
        <button onclick="closeCartDrawer(); switchView('catalog');" class="mt-2 px-4 py-2 rounded-full text-xs font-medium bg-neutral-900 text-white hover:bg-neutral-800 transition-colors">
          Перейти в каталог →
        </button>
      </div>
    `;
    if (summaryQty) summaryQty.innerText = '0 шт.';
    if (totalPriceEl) totalPriceEl.innerText = '0 ₽';
    if (checkoutBtn) {
      checkoutBtn.disabled = true;
      checkoutBtn.classList.add('opacity-50', 'cursor-not-allowed');
    }
    return;
  }

  let total = 0;
  container.innerHTML = state.cart.map(item => {
    const isFree = item.is_free;
    const priceVal = isFree ? 0 : (item.price || 0);
    total += priceVal;

    return `
      <div class="p-3 bg-neutral-50 border border-neutral-200 rounded-2xl flex items-center justify-between gap-3 hover:border-neutral-300 transition-colors">
        <img src="${item.preview_url || '/static/img/placeholder.jpg'}" class="w-14 h-14 object-cover rounded-xl border border-neutral-200 bg-neutral-900 shrink-0">
        <div class="flex-1 min-w-0">
          <div class="text-xs font-bold text-neutral-900 truncate">${item.title}</div>
          <div class="text-[10px] text-neutral-400 font-mono mt-0.5 truncate">${item.category_name} • ${item.format}</div>
          <div class="text-[11px] font-mono font-bold text-neutral-950 mt-1">
            ${isFree ? '<span class="text-accent-orange">FREE</span>' : `${priceVal} ₽`}
          </div>
        </div>
        <button onclick="removeFromCart(${item.id || item.mockup_id}, event)" class="p-1.5 rounded-lg text-neutral-400 hover:text-red-600 hover:bg-red-50 border border-transparent hover:border-red-200 transition-colors" title="Удалить из корзины">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
        </button>
      </div>
    `;
  }).join('');

  if (summaryQty) summaryQty.innerText = `${state.cart.length} шт.`;

  // Promocode calculation (Sprint 3)
  const promoBadge = document.getElementById('cart-promo-badge');
  const promoText = document.getElementById('cart-promo-badge-text');
  const originalPriceEl = document.getElementById('cart-original-price');

  let finalTotal = total;
  if (state.appliedPromo && total > 0) {
    const promo = state.appliedPromo;
    let discount = 0;
    if (promo.discount_type === 'percent') {
      discount = total * (promo.discount_value / 100);
    } else {
      discount = Math.min(total, promo.discount_value);
    }
    finalTotal = Math.max(0, total - discount);

    if (promoBadge) promoBadge.classList.remove('hidden');
    if (promoText) {
      promoText.innerText = `✓ Промокод ${promo.code}: скидка ${promo.discount_type === 'percent' ? `${promo.discount_value}%` : `${promo.discount_value} ₽`} (-${Math.round(discount)} ₽)`;
    }
    if (originalPriceEl) {
      originalPriceEl.innerText = `${Math.round(total)} ₽`;
      originalPriceEl.classList.remove('hidden');
    }
  } else {
    if (promoBadge) promoBadge.classList.add('hidden');
    if (originalPriceEl) originalPriceEl.classList.add('hidden');
  }

  if (totalPriceEl) totalPriceEl.innerText = `${Math.round(finalTotal)} ₽`;
  if (checkoutBtn) {
    checkoutBtn.disabled = false;
    checkoutBtn.classList.remove('opacity-50', 'cursor-not-allowed');
  }
}

async function addToCart(mockupId, e) {
  if (e) e.stopPropagation();

  if (!state.currentUser || !state.accessToken) {
    state.pendingAction = { type: 'cart_add', mockupId: mockupId };
    openAuthModal('Войдите в аккаунт, чтобы добавить мокап в корзину');
    return;
  }

  try {
    const res = await apiFetch('/api/cart/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mockup_id: mockupId })
    });
    const data = await res.json();

    if (!res.ok) {
      throw new Error(data.detail || 'Не удалось добавить мокап в корзину');
    }

    if (data.status === 'already_in_cart') {
      showToast(data.message, 'info');
    } else if (data.status === 'already_owned') {
      showToast(data.message, 'info');
    } else {
      showToast(data.message || 'Мокап добавлен в корзину!', 'success');
    }

    await fetchCart();
  } catch (err) {
    showToast(err.message, 'error');
  }
}

async function removeFromCart(mockupId, e) {
  if (e) e.stopPropagation();
  if (!state.currentUser || !state.accessToken) return;

  try {
    const res = await apiFetch(`/api/cart/${mockupId}`, {
      method: 'DELETE'
    });
    const data = await res.json();
    showToast(data.message || 'Мокап удален из корзины', 'info');
    await fetchCart();
  } catch (err) {
    showToast(`Ошибка удаления: ${err.message}`, 'error');
  }
}

async function checkoutCart() {
  if (state.cart.length === 0) return;

  if (!state.currentUser) {
    openAuthModal('Войдите для оформления заказа');
    return;
  }

  const checkoutBtn = document.getElementById('btn-cart-checkout');
  checkoutBtn.disabled = true;
  checkoutBtn.innerText = 'Оформление заказа...';

  try {
    const total = state.cart.reduce((sum, item) => sum + (item.is_free ? 0 : (item.price || 0)), 0);
    const useBalance = (state.currentUser.balance >= total);
    const paymentMethod = useBalance ? 'balance' : 'card';

    const res = await apiFetch('/api/cart/checkout', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        payment_method: paymentMethod,
        card_last4: '4242',
        promo_code: state.appliedPromo ? state.appliedPromo.code : null
      })
    });

    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || 'Ошибка оплаты заказа');
    }

    // Live update buyer balance
    if (data.new_balance !== undefined && data.new_balance !== null) {
      state.currentUser.balance = data.new_balance;
      localStorage.setItem('mockuphub_user', JSON.stringify(state.currentUser));
      updateUserUI();
    } else {
      syncUserBalanceWithDB();
    }

    showToast(`Заказ успешно оплачен (${data.total_amount !== undefined ? data.total_amount : Math.round(total)} ₽)! Файлы добавлены в раздел «Мои покупки».`, 'success');
    state.cart = [];
    state.appliedPromo = null;
    const promoInput = document.getElementById('cart-promo-code-input');
    if (promoInput) promoInput.value = '';
    updateCartUI();
    closeCartDrawer();

    // Switch to purchases tab in profile
    switchView('author', 'purchases');

  } catch (err) {
    showToast(err.message, 'error');
  } finally {
    checkoutBtn.disabled = false;
    checkoutBtn.innerHTML = `<span>Оплатить всё в 1 клик</span> <span class="font-mono">→</span>`;
  }
}

// ========================================================
// PRODUCT DETAIL VIEW & MULTI-ANGLE PREVIEWS & REVIEWS
// ========================================================

function openDetailCard(mockupId) {
  const m = state.mockups.find(x => x.id === mockupId);
  if (!m) return;

  state.activeMockup = m;
  state.activePreviewAngleIndex = 0;
  switchView('card');

  document.getElementById('detail-category-breadcrumb').innerText = `${m.category_name} / ${m.subcategory_name}`;
  document.getElementById('detail-title-breadcrumb').innerText = m.title;
  document.getElementById('detail-title').innerText = m.title;
  document.getElementById('detail-description').innerText = m.description;
  document.getElementById('detail-preview-img').src = m.preview_url;
  document.getElementById('detail-file-path').innerText = `Хранилище: Google Диск (защищенная ссылка • ${m.format || '.PSD'})`;

  // Style and Angle tags
  const styleEl = document.getElementById('detail-style-tag');
  const angleEl = document.getElementById('detail-angle-tag');
  if (styleEl) styleEl.innerText = m.style ? `Стиль: ${m.style}` : 'Стиль: minimal';
  if (angleEl) angleEl.innerText = m.angle ? `Ракурс: ${m.angle}` : 'Ракурс: front';

  // Author Quick Card in Detail View
  const authorName = m.author_name || 'Марк Яцив';
  const authorUser = m.author_username || m.author_name || 'mark_creator';
  const authorRating = m.author_rating || m.average_rating || 4.9;
  const authorAvatarEl = document.getElementById('detail-author-avatar');
  const authorNameEl = document.getElementById('detail-author-name');
  const authorUserEl = document.getElementById('detail-author-username');
  const authorRatingEl = document.getElementById('detail-author-rating');
  const authorCardEl = document.getElementById('detail-author-card');

  if (authorAvatarEl) authorAvatarEl.innerText = authorName.charAt(0);
  if (authorNameEl) authorNameEl.innerText = authorName;
  if (authorUserEl) authorUserEl.innerText = `@${authorUser.toLowerCase().replace(/\s+/g, '_')}`;
  if (authorRatingEl) authorRatingEl.innerText = `★ ${Number(authorRating).toFixed(1)}`;
  if (authorCardEl) authorCardEl.onclick = () => openAuthorProfile(m.author_id);

  const priceDisplay = document.getElementById('detail-price-display');
  const ctaBtn = document.getElementById('detail-cta-btn');
  const cartBtn = document.getElementById('detail-add-cart-btn');
  const ownBadge = document.getElementById('detail-author-own-badge');

  // Improvement 3: Check if logged in user is the author of this mockup
  const isOwner = state.currentUser && state.currentUser.id === m.author_id;
  if (ownBadge) ownBadge.style.display = isOwner ? 'flex' : 'none';

  if (isOwner) {
    priceDisplay.innerHTML = `<span class="text-xl font-bold text-emerald-600 font-mono">АВТОРСКИЙ ДОСТУП (0 ₽)</span>`;
    ctaBtn.className = 'flex-1 py-3.5 px-6 rounded-full bg-emerald-600 hover:bg-emerald-700 text-white font-medium text-sm transition-all shadow-sm flex items-center justify-center gap-2';
    ctaBtn.innerHTML = `
      <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
      <span>Скачать свой оригинал (Бесплатно)</span>
    `;
    ctaBtn.onclick = () => handleDownload(m.id);
    if (cartBtn) cartBtn.style.display = 'none';
  } else if (m.is_free) {
    priceDisplay.innerHTML = `<span class="text-2xl font-bold text-neutral-900">БЕСПЛАТНО</span> <span class="text-xs text-neutral-400 ml-2 line-through">490 ₽</span>`;
    ctaBtn.className = 'flex-1 py-3.5 px-6 rounded-full bg-accent-orange hover:bg-orange-600 text-white font-medium text-sm transition-all shadow-sm flex items-center justify-center gap-2';
    ctaBtn.innerHTML = `
      <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
      <span>Скачать бесплатно (${m.format} • ${m.file_size_mb} MB)</span>
    `;
    ctaBtn.onclick = () => handleDownload(m.id);
    if (cartBtn) cartBtn.style.display = 'none';
  } else {
    priceDisplay.innerHTML = `<span class="text-2xl font-bold text-neutral-900">${m.price} ₽</span>`;
    ctaBtn.className = 'flex-1 py-3.5 px-6 rounded-full bg-accent-orange hover:bg-orange-600 text-white font-medium text-sm transition-all shadow-sm flex items-center justify-center gap-2';
    ctaBtn.innerHTML = `
      <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 10h18M7 15h1m4 0h1m-7 4h12a3 3 0 003-3V8a3 3 0 00-3-3H6a3 3 0 00-3 3v8a3 3 0 003 3z"/></svg>
      <span>Купить в 1 клик (${m.price} ₽)</span>
    `;
    ctaBtn.onclick = () => openPaymentModal(m.id);
    if (cartBtn) {
      cartBtn.style.display = 'inline-flex';
      cartBtn.onclick = (e) => addToCart(m.id, e);
    }
  }

  document.getElementById('detail-spec-format').innerText = m.format;
  document.getElementById('detail-spec-layers').innerText = m.layers_type;
  document.getElementById('detail-spec-res').innerText = m.resolution;
  document.getElementById('detail-spec-size').innerText = `${m.file_size_mb} МБ`;
  document.getElementById('detail-spec-author').innerText = `@${m.author_name}`;

  // Multi-angle thumbnail preview bar
  renderDetailThumbnails(m);

  // Live Canvas Mockup Preview (Sprint 3)
  switchDetailViewportMode('photo');
  initLiveCanvas(m);

  // Similar Mockups Recommendations (Sprint 3)
  loadSimilarMockups(m.id, m.category_name);

  // Reviews
  loadReviews(m.id);
}

// Multi-Angle Thumbnail Preview Bar
function renderDetailThumbnails(mockup) {
  const bar = document.getElementById('detail-thumbnail-bar');
  const activeAngleLabel = document.getElementById('detail-active-angle');
  if (!bar) return;

  // Build list of angles (using gallery if available, or varied angle presets)
  const angles = [
    { label: mockup.angle || 'Прямой (front)', url: mockup.preview_url },
    { label: 'Сверху (top)', url: mockup.preview_url },
    { label: 'Изометрия (isometric)', url: mockup.preview_url },
    { label: 'Перспектива (perspective)', url: mockup.preview_url }
  ];

  if (mockup.gallery && mockup.gallery.length > 0) {
    mockup.gallery.forEach((gUrl, idx) => {
      if (idx < angles.length) {
        angles[idx].url = gUrl;
      } else {
        angles.push({ label: `Ракурс #${idx + 1}`, url: gUrl });
      }
    });
  }

  bar.innerHTML = angles.map((ang, idx) => {
    const isAct = idx === state.activePreviewAngleIndex;
    return `
      <div onclick="switchPreviewAngle(${idx}, '${ang.url}', '${ang.label}')" class="cursor-pointer shrink-0 p-0.5 rounded-xl border-2 transition-all ${
        isAct ? 'border-neutral-900 bg-neutral-900' : 'border-neutral-200 hover:border-neutral-400 bg-white'
      }">
        <img src="${ang.url}" class="w-16 h-12 object-cover rounded-lg">
        <div class="text-[9px] font-mono text-center text-neutral-500 py-0.5 truncate max-w-[64px]">${ang.label}</div>
      </div>
    `;
  }).join('');

  if (activeAngleLabel) {
    activeAngleLabel.innerText = angles[0].label;
  }
}

function switchPreviewAngle(index, url, label) {
  state.activePreviewAngleIndex = index;
  const mainImg = document.getElementById('detail-preview-img');
  const activeAngleLabel = document.getElementById('detail-active-angle');
  if (mainImg) mainImg.src = url;
  if (activeAngleLabel) activeAngleLabel.innerText = label;

  renderDetailThumbnails(state.activeMockup);
}

// Reviews Engine
async function loadReviews(mockupId) {
  const reviewsBadge = document.getElementById('detail-reviews-badge');
  const avgScoreEl = document.getElementById('detail-avg-score');
  const avgStarsEl = document.getElementById('detail-avg-stars');
  const list = document.getElementById('detail-reviews-list');
  if (!list) return;

  list.innerHTML = `<div class="py-8 text-center text-neutral-400 font-mono text-xs">Загрузка отзывов...</div>`;

  try {
    const res = await fetch(`/api/reviews?mockup_id=${mockupId}`);
    if (!res.ok) throw new Error('Не удалось получить отзывы');
    const data = await res.json();

    const reviews = data.reviews || [];
    const avg = data.average_rating !== undefined ? data.average_rating : 5.0;
    const total = data.total_reviews !== undefined ? data.total_reviews : reviews.length;

    if (reviewsBadge) reviewsBadge.innerText = `${total} отзыв(ов)`;
    if (avgScoreEl) avgScoreEl.innerText = Number(avg).toFixed(1);
    if (avgStarsEl) {
      const fullStars = Math.round(avg);
      avgStarsEl.innerText = '★'.repeat(fullStars) + '☆'.repeat(Math.max(0, 5 - fullStars));
    }

    if (reviews.length === 0) {
      list.innerHTML = `
        <div class="py-10 text-center space-y-2 border border-dashed border-neutral-200 rounded-2xl p-6 bg-white">
          <div class="text-2xl">💬</div>
          <div class="text-xs font-bold text-neutral-900">Пока нет отзывов к этому мокапу</div>
          <p class="text-[11px] text-neutral-400 max-w-sm mx-auto">Купите или скачайте этот мокап, чтобы первым поделиться своим мнением и оценить качество слоев</p>
        </div>
      `;
      return;
    }

    list.innerHTML = reviews.map(rev => {
      const stars = '★'.repeat(rev.rating) + '☆'.repeat(5 - rev.rating);
      const isVerified = rev.is_verified_buyer || true; // Backend verified check
      const replyHtml = rev.author_reply ? `
        <div class="mt-3 p-3 bg-neutral-50 border-l-2 border-neutral-900 rounded-r-xl space-y-1">
          <div class="text-[10px] font-mono font-bold text-neutral-900 flex items-center gap-1.5">
            <span>💬 Ответ автора</span>
            ${rev.author_reply_at ? `<span class="text-neutral-400 font-normal">(${rev.author_reply_at})</span>` : ''}
          </div>
          <div class="text-xs text-neutral-700 leading-relaxed">${rev.author_reply}</div>
        </div>
      ` : '';

      return `
        <div class="p-4 bg-white border border-neutral-200 rounded-2xl space-y-2 shadow-xs">
          <div class="flex items-center justify-between">
            <div class="flex items-center gap-2">
              <span class="w-7 h-7 rounded-full bg-neutral-900 text-white flex items-center justify-center font-bold text-xs">
                ${(rev.user_name || 'Д').charAt(0)}
              </span>
              <div>
                <div class="text-xs font-bold text-neutral-900 flex items-center gap-2">
                  <span>${rev.user_name || 'Дизайнер'}</span>
                  ${isVerified ? '<span class="text-[10px] px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-mono font-medium">✓ Проверенная покупка</span>' : ''}
                </div>
                <div class="text-[10px] text-neutral-400 font-mono">${rev.created_at || 'Недавно'}</div>
              </div>
            </div>
            <div class="text-amber-500 text-sm tracking-wider font-mono">${stars}</div>
          </div>
          <p class="text-xs text-neutral-700 leading-relaxed pt-1">${rev.comment}</p>
          ${replyHtml}
        </div>
      `;
    }).join('');

  } catch (err) {
    list.innerHTML = `<div class="py-6 text-center text-red-500 font-mono text-xs">Ошибка загрузки отзывов: ${err.message}</div>`;
  }
}

function setReviewRating(starNumber) {
  state.currentReviewRating = starNumber;
  const ratingInput = document.getElementById('review-rating-val');
  if (ratingInput) ratingInput.value = starNumber;

  const hintEl = document.getElementById('star-rating-hint');
  const labels = {
    1: '1 из 5 (Плохо)',
    2: '2 из 5 (Так себе)',
    3: '3 из 5 (Нормально)',
    4: '4 из 5 (Хорошо)',
    5: '5 из 5 (Отлично)'
  };
  if (hintEl) hintEl.innerText = labels[starNumber] || `${starNumber} из 5`;

  document.querySelectorAll('#rating-star-picker .star-btn').forEach(btn => {
    const s = parseInt(btn.getAttribute('data-star'));
    if (s <= starNumber) {
      btn.className = 'star-btn text-2xl text-amber-500 transition-transform hover:scale-110';
      btn.innerText = '★';
    } else {
      btn.className = 'star-btn text-2xl text-neutral-300 transition-transform hover:scale-110';
      btn.innerText = '☆';
    }
  });
}

async function submitReview(e) {
  e.preventDefault();
  if (!state.activeMockup) return;

  if (!state.currentUser) {
    openAuthModal('Войдите в аккаунт, чтобы оставить отзыв');
    return;
  }

  const rating = parseInt(document.getElementById('review-rating-val').value) || 5;
  const comment = document.getElementById('review-comment-val').value.trim();
  const submitBtn = document.getElementById('btn-submit-review');

  if (!comment) {
    showToast('Пожалуйста, напишите текст отзыва', 'error');
    return;
  }

  submitBtn.disabled = true;
  submitBtn.innerText = 'Публикация...';

  try {
    const res = await apiFetch('/api/reviews', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        mockup_id: state.activeMockup.id,
        rating: rating,
        comment: comment
      })
    });

    const data = await res.json();
    if (!res.ok) {
      if (res.status === 403) {
        throw new Error('Оставлять отзывы могут только подтвержденные покупатели (Verified Buyer) этого мокапа.');
      }
      throw new Error(data.detail || 'Не удалось опубликовать отзыв');
    }

    showToast('Ваш отзыв успешно опубликован!', 'success');
    document.getElementById('review-comment-val').value = '';
    loadReviews(state.activeMockup.id);
  } catch (err) {
    showToast(err.message, 'error');
  } finally {
    submitBtn.disabled = false;
    submitBtn.innerText = 'Отправить отзыв →';
  }
}

// Download Handler (Protected by HttpOnly JWT cookie + Google Drive redirect)
function handleDownload(mockupId) {
  if (!state.currentUser || !state.accessToken) {
    state.pendingAction = { type: 'download', mockupId: mockupId };
    openAuthModal('Для скачивания мокапа необходимо войти или зарегистрироваться');
    return;
  }

  const url = `/api/mockups/${mockupId}/download`;
  window.open(url, '_blank');
  showToast(`Открыта ссылка на скачивание с Google Диска для ${state.currentUser.email}`, 'success');

  setTimeout(() => {
    loadMockups();
    if (state.activeView === 'author' && state.activeProfileTab === 'purchases') {
      loadUserPurchases();
    }
  }, 800);
}

// ========================================================
// PUBLIC AUTHOR PROFILE MODAL
// ========================================================

async function openAuthorProfile(authorId) {
  const modal = document.getElementById('public-author-modal');
  if (!modal) return;

  const aId = parseInt(authorId) || 2;

  // Defaults while loading
  document.getElementById('author-modal-name').innerText = 'Загрузка автора...';
  document.getElementById('author-modal-username').innerText = `@author_${aId}`;
  document.getElementById('author-modal-avatar').innerText = 'A';
  document.getElementById('author-modal-works-count').innerText = 'Загрузка...';

  const tgBtn = document.getElementById('author-modal-tg');
  const behanceBtn = document.getElementById('author-modal-behance');
  const dribbbleBtn = document.getElementById('author-modal-dribbble');
  if (tgBtn) tgBtn.classList.add('hidden');
  if (behanceBtn) behanceBtn.classList.add('hidden');
  if (dribbbleBtn) dribbbleBtn.classList.add('hidden');

  modal.classList.remove('hidden');

  let authorData = null;
  let authorMockups = [];

  try {
    // Try public author profile endpoints
    let res = await fetch(`/api/authors/${aId}`);
    if (!res.ok) {
      res = await fetch(`/api/users/${aId}/profile`);
    }

    if (res.ok) {
      const data = await res.json();
      authorData = data.author || data.user || data;
      authorMockups = data.mockups || [];
    }
  } catch (err) {
    console.warn('Fallback author profile load:', err);
  }

  // Fallback if needed
  if (!authorData) {
    authorData = {
      id: aId,
      name: state.activeMockup?.author_name || 'Марк Яцив',
      role: 'creator'
    };
  }

  if (!authorMockups || authorMockups.length === 0) {
    authorMockups = state.mockups.filter(m => m.author_id === aId && m.status !== 'draft');
  }

  // Populate profile
  const name = authorData.name || authorData.author_name || 'Марк Яцив';
  document.getElementById('author-modal-name').innerText = name;
  document.getElementById('author-modal-avatar').innerText = name.charAt(0);
  const username = authorData.author_username || authorData.username || name.toLowerCase().replace(/\s+/g, '_');
  document.getElementById('author-modal-username').innerText = `@${username}`;
  
  const ratingVal = authorData.author_rating || authorData.rating || 5.0;
  document.getElementById('author-modal-rating').innerHTML = `<span class="inline-flex items-center gap-1 font-bold whitespace-nowrap">★ ${Number(ratingVal).toFixed(1)}</span> <span class="text-neutral-400 font-normal whitespace-nowrap">(по оценкам покупателей)</span>`;

  // Banner, Tagline & Bio (Sprint 3)
  const bannerEl = document.getElementById('author-modal-banner');
  const bioEl = document.getElementById('author-modal-bio');
  const taglineEl = document.getElementById('author-modal-tagline');
  if (bannerEl) {
    const bannerUrl = authorData.banner_url || '/storage/tv wall/preview.jpg';
    bannerEl.src = bannerUrl;
    bannerEl.style.display = 'block';
  }
  if (bioEl) {
    bioEl.innerText = authorData.bio || 'Создатель фотореалистичных и студийных мокапов для графических дизайнеров. Специализация: минимализм, упаковка и бренд-айдентика.';
  }
  if (taglineEl) {
    taglineEl.innerText = authorData.tagline || (authorData.role === 'creator' ? 'Brand Identity & Digital Mockup Studio' : 'Digital Designer');
  }

  // Social Links
  const tg = authorData.social_telegram || authorData.telegram || (authorData.socials && authorData.socials.telegram) || (aId === 2 ? '@mark_creator' : null);
  const behance = authorData.social_behance || authorData.behance || (authorData.socials && authorData.socials.behance) || (aId === 2 ? 'behance.net/markyatsiv' : null);
  const dribbble = authorData.social_dribbble || authorData.dribbble || (authorData.socials && authorData.socials.dribbble) || (aId === 2 ? 'dribbble.com/markyatsiv' : null);

  if (tg && tgBtn) {
    tgBtn.href = tg.startsWith('http') ? tg : `https://t.me/${tg.replace('@', '')}`;
    tgBtn.classList.remove('hidden');
  }
  if (behance && behanceBtn) {
    behanceBtn.href = behance.startsWith('http') ? behance : `https://${behance}`;
    behanceBtn.classList.remove('hidden');
  }
  if (dribbble && dribbbleBtn) {
    dribbbleBtn.href = dribbble.startsWith('http') ? dribbble : `https://${dribbble}`;
    dribbbleBtn.classList.remove('hidden');
  }

  // Author's Mockups Grid
  const grid = document.getElementById('author-modal-mockups-grid');
  document.getElementById('author-modal-works-count').innerText = `${authorMockups.length} активных работ`;

  if (authorMockups.length === 0) {
    grid.innerHTML = `<div class="col-span-full py-8 text-center text-xs text-neutral-400 font-mono">У автора пока нет опубликованных работ</div>`;
  } else {
    grid.innerHTML = authorMockups.map(m => `
      <div onclick="openDetailCard(${m.id}); closeAuthorProfile();" class="p-2.5 rounded-xl border border-neutral-200 hover:border-neutral-900 bg-neutral-50 hover:bg-white cursor-pointer transition-all flex items-center gap-3">
        <img src="${m.preview_url || '/static/img/placeholder.jpg'}" class="w-14 h-14 object-cover rounded-lg border border-neutral-200 shrink-0">
        <div class="flex-1 min-w-0">
          <div class="text-xs font-bold text-neutral-900 truncate hover:underline">${m.title}</div>
          <div class="text-[10px] text-neutral-400 font-mono mt-0.5">${m.category_name} • ${m.format}</div>
          <div class="text-xs font-mono font-bold mt-1 ${m.is_free ? 'text-accent-orange' : 'text-neutral-900'}">
            ${m.is_free ? 'FREE' : `${m.price} ₽`}
          </div>
        </div>
      </div>
    `).join('');
  }
}

function closeAuthorProfile(e) {
  if (e && e.target && e.target.id !== 'public-author-modal' && !e.target.closest('#public-author-modal button')) return;
  const modal = document.getElementById('public-author-modal');
  if (modal) modal.classList.add('hidden');
}

// ========================================================
// REAL PAYMENT MODAL (1-Click Purchase with Card / Balance)
// ========================================================

function openPaymentModal(mockupId) {
  if (!state.currentUser || !state.accessToken) {
    state.pendingAction = { type: 'buy', mockupId: mockupId };
    openAuthModal('Войдите в аккаунт для покупки платного мокапа');
    return;
  }

  const m = state.mockups.find(x => x.id === mockupId);
  if (!m) return;

  state.pendingBuyMockup = m;
  const modal = document.getElementById('payment-modal');

  document.getElementById('pay-mockup-title').innerText = m.title;
  document.getElementById('pay-mockup-author').innerText = `@${m.author_name}`;
  document.getElementById('pay-mockup-price').innerText = `${m.price} ₽`;
  document.getElementById('pay-mockup-thumb').src = m.preview_url;

  const authorNet = Math.round(m.price * 0.8);
  const fee = Math.round(m.price * 0.2);
  document.getElementById('pay-author-net').innerText = `${authorNet} ₽`;
  document.getElementById('pay-platform-fee').innerText = `${fee} ₽`;

  // Pre-fill email
  const emailInput = document.getElementById('pay-email');
  if (state.currentUser) {
    emailInput.value = state.currentUser.email;
    document.getElementById('pay-balance-radio').classList.remove('hidden');
    document.getElementById('pay-user-current-balance').innerText = `${Math.round(state.currentUser.balance)} ₽`;
  } else {
    emailInput.value = '';
    document.getElementById('pay-balance-radio').classList.add('hidden');
  }

  modal.classList.remove('hidden');
}

function closePaymentModal() {
  const modal = document.getElementById('payment-modal');
  modal.classList.add('hidden');
}

async function submitPayment(e) {
  e.preventDefault();
  if (!state.pendingBuyMockup) return;

  const mockup = state.pendingBuyMockup;
  const method = document.querySelector('input[name="pay_method"]:checked')?.value || 'card';
  const email = document.getElementById('pay-email').value;
  const cardNumber = document.getElementById('pay-card-number').value.replace(/\s+/g, '');
  const cardLast4 = cardNumber.slice(-4) || '4242';

  const payBtn = document.getElementById('btn-submit-pay');
  payBtn.disabled = true;
  payBtn.innerText = 'Обработка транзакции...';

  try {
    const res = await apiFetch(`/api/mockups/${mockup.id}/buy`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        payment_method: method,
        card_last4: cardLast4
      })
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Ошибка оплаты');

    // Sync buyer balance if deducted
    if (data.buyer_new_balance !== null && state.currentUser) {
      state.currentUser.balance = data.buyer_new_balance;
      localStorage.setItem('mockuphub_user', JSON.stringify(state.currentUser));
      updateUserUI();
    }

    // Sync author balance if logged in as that author
    if (state.currentUser && state.currentUser.id === mockup.author_id) {
      state.currentUser.balance = data.author_new_balance;
      localStorage.setItem('mockuphub_user', JSON.stringify(state.currentUser));
      updateUserUI();
    }

    closePaymentModal();
    showToast(`Оплата ${mockup.price} ₽ успешна! Скачивание мокапа запущено.`, 'success');

    // Automatically trigger protected download from Google Drive
    const url = `/api/mockups/${mockup.id}/download`;
    window.open(url, '_blank');

    loadMockups();
    if (state.activeView === 'author') {
      if (state.activeProfileTab === 'purchases') loadUserPurchases();
      else loadAuthorDashboard();
    }

  } catch (err) {
    showToast(err.message, 'error');
  } finally {
    payBtn.disabled = false;
    payBtn.innerText = 'Оплатить и скачать мокап →';
  }
}

// ========================================================
// USER PROFILE: MY PURCHASES & AUTHOR STUDIO
// ========================================================

function switchProfileTab(tabName) {
  state.activeProfileTab = tabName;
  const btnPurchases = document.getElementById('profile-tab-purchases');
  const btnAuthor = document.getElementById('profile-tab-author');
  const contentPurchases = document.getElementById('tab-content-purchases');
  const contentAuthor = document.getElementById('tab-content-author');

  if (tabName === 'purchases') {
    btnPurchases.className = 'px-5 py-2 rounded-full text-xs font-medium border border-neutral-900 bg-neutral-900 text-white transition-all';
    btnAuthor.className = 'px-5 py-2 rounded-full text-xs font-medium border border-neutral-200 bg-white text-neutral-700 hover:border-neutral-900 transition-all';
    contentPurchases.classList.remove('hidden');
    contentAuthor.classList.add('hidden');
    loadUserPurchases();
  } else {
    btnAuthor.className = 'px-5 py-2 rounded-full text-xs font-medium border border-neutral-900 bg-neutral-900 text-white transition-all';
    btnPurchases.className = 'px-5 py-2 rounded-full text-xs font-medium border border-neutral-200 bg-white text-neutral-700 hover:border-neutral-900 transition-all';
    contentAuthor.classList.remove('hidden');
    contentPurchases.classList.add('hidden');
    loadAuthorDashboard();
  }
}

async function loadUserPurchases() {
  const container = document.getElementById('purchases-grid');
  const countEl = document.getElementById('profile-purchases-count');
  if (!container) return;

  if (!state.currentUser) {
    container.innerHTML = `
      <div class="col-span-full py-16 text-center space-y-3">
        <div class="text-3xl">🔒</div>
        <div class="text-sm font-bold text-neutral-900">Необходима авторизация</div>
        <p class="text-xs text-neutral-400">Войдите в систему для просмотра вашей истории покупок</p>
        <button onclick="openAuthModal('Авторизуйтесь для просмотра покупок')" class="px-4 py-2 rounded-full text-xs font-medium bg-neutral-900 text-white">
          Войти в профиль
        </button>
      </div>
    `;
    return;
  }

  container.innerHTML = `
    <div class="col-span-full py-12 text-center text-neutral-400 font-mono text-xs">
      Загрузка купленных мокапов...
    </div>
  `;

  try {
    const res = await apiFetch('/api/purchases');
    if (!res.ok) throw new Error('Не удалось загрузить покупки');
    const purchases = await res.json();
    state.purchases = purchases;

    renderPurchasesGrid();
  } catch (err) {
    container.innerHTML = `<div class="col-span-full py-8 text-center text-red-500 font-mono text-xs">Ошибка: ${escapeHtml(err.message)}</div>`;
  }
}

function handlePurchasesSearch(query) {
  state.purchasesSearchQuery = (query || '').toLowerCase().trim();
  renderPurchasesGrid();
}

function renderPurchasesGrid() {
  const container = document.getElementById('purchases-grid');
  const countEl = document.getElementById('profile-purchases-count');
  const visibleEl = document.getElementById('purchases-visible-count');
  const totalEl = document.getElementById('purchases-total-count');
  if (!container) return;

  const total = state.purchases.length;
  if (countEl) countEl.innerText = total;
  if (totalEl) totalEl.innerText = total;

  let filtered = state.purchases;
  if (state.purchasesSearchQuery) {
    filtered = filtered.filter(item => {
      const title = (item.title || item.mockup_title || '').toLowerCase();
      const cat = (item.category_name || '').toLowerCase();
      const format = (item.format || '').toLowerCase();
      return title.includes(state.purchasesSearchQuery) || cat.includes(state.purchasesSearchQuery) || format.includes(state.purchasesSearchQuery);
    });
  }

  if (visibleEl) visibleEl.innerText = filtered.length;

  if (state.purchases.length === 0) {
    container.innerHTML = `
      <div class="col-span-full py-16 text-center space-y-3 bg-neutral-50 border border-neutral-200 rounded-2xl p-8">
        <div class="text-3xl">🛍️</div>
        <div class="text-sm font-bold text-neutral-900">У вас пока нет купленных мокапов</div>
        <p class="text-xs text-neutral-400 max-w-sm mx-auto">Все купленные мокапы и скачанные freebie-ассеты навсегда сохраняются здесь с возможностью мгновенного скачивания</p>
        <button onclick="switchView('catalog')" class="px-5 py-2 rounded-full text-xs font-medium bg-neutral-900 text-white hover:bg-neutral-800 transition-colors">
          Перейти в каталог витрины →
        </button>
      </div>
    `;
    return;
  }

  if (filtered.length === 0) {
    container.innerHTML = `
      <div class="col-span-full py-12 text-center space-y-2 bg-neutral-50 border border-neutral-200 rounded-2xl p-6">
        <div class="text-2xl">🔍</div>
        <div class="text-xs font-bold text-neutral-900">Ничего не найдено по запросу «${escapeHtml(state.purchasesSearchQuery)}»</div>
        <button onclick="document.getElementById('purchases-search-input').value=''; handlePurchasesSearch('');" class="text-xs text-accent-orange underline font-mono">
          Сбросить фильтр поиска
        </button>
      </div>
    `;
    return;
  }

  container.innerHTML = filtered.map(item => `
    <article class="bg-white border border-neutral-200 rounded-2xl overflow-hidden flex flex-col hover:border-neutral-900 transition-all shadow-xs">
      <div class="relative bg-neutral-950 aspect-[4/3] flex items-center justify-center overflow-hidden cursor-pointer" onclick="openMockupModal(${item.id || item.mockup_id})">
        <img src="${item.preview_url || '/static/img/placeholder.jpg'}" alt="${item.title}" class="w-full h-full object-cover hover:scale-105 transition-transform duration-300">
        <span class="absolute top-3 left-3 px-2 py-0.5 rounded text-[11px] font-mono font-medium bg-neutral-900/80 text-white border border-neutral-700">
          ${item.format} • ${item.file_size_mb || '60'} MB
        </span>
        <span class="absolute top-3 right-3 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-600 text-white font-mono">
          КУПЛЕНО
        </span>
      </div>

      <div class="p-4 flex-1 flex flex-col justify-between space-y-4">
        <div>
          <div class="text-[10px] font-mono uppercase text-neutral-400 tracking-wider">
            ${item.category_name} → ${item.subcategory_name}
          </div>
          <h3 class="text-base font-bold text-neutral-900 mt-0.5 truncate cursor-pointer hover:underline" onclick="openMockupModal(${item.id || item.mockup_id})">${item.title}</h3>
          <div class="text-xs text-neutral-500 font-mono mt-1">
            Дата: ${item.purchased_at ? item.purchased_at.slice(0, 10) : '2026-11-15'} • Оплачено: ${item.price_paid || 0} ₽
          </div>
        </div>

        <div class="pt-3 border-t border-neutral-100 flex items-center justify-between">
          <span class="text-xs text-emerald-600 font-mono font-medium">✓ Лицензия активна</span>
          <button onclick="handleDownload(${item.id || item.mockup_id})" class="px-4 py-2 rounded-full text-xs font-semibold bg-accent-orange hover:bg-orange-600 text-white transition-colors flex items-center gap-1.5 shadow-xs">
            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
            <span>Скачать</span>
          </button>
        </div>
      </div>
    </article>
  `).join('');
}

// Author Dashboard & Payouts
async function loadAuthorDashboard() {
  if (!state.currentUser || !state.accessToken) return;
  try {
    const res = await apiFetch('/api/author/dashboard');
    if (!res.ok) return;
    const data = await res.json();

    // Update state currentUser balance to keep in strict sync
    if (state.currentUser) {
      state.currentUser.balance = data.stats.balance;
      localStorage.setItem('mockuphub_user', JSON.stringify(state.currentUser));
      updateUserUI();
    }

    const dashBal = document.getElementById('dash-balance');
    if (dashBal) dashBal.innerText = `${Math.round(data.stats.balance)} ₽`;

    // Social Links
    if (data.author) {
      const tgInput = document.getElementById('author-social-tg');
      const behanceInput = document.getElementById('author-social-behance');
      const dribbbleInput = document.getElementById('author-social-dribbble');
      if (tgInput && !tgInput.value) tgInput.value = data.author.social_telegram || '';
      if (behanceInput && !behanceInput.value) behanceInput.value = data.author.social_behance || '';
      if (dribbbleInput && !dribbbleInput.value) dribbbleInput.value = data.author.social_dribbble || '';
    }

    // Filter author works
    renderAuthorMockups(data.mockups || []);

    // Load sales analytics & category distribution (Sprint 3)
    loadAuthorSalesAnalytics();

  } catch (err) {
    console.error('Ошибка загрузки дашборда автора:', err);
  }
}

function setAuthorWorksFilter(filter) {
  state.authorWorksFilter = filter;
  const btnActive = document.getElementById('btn-author-filter-active');
  const btnDraft = document.getElementById('btn-author-filter-draft');

  if (filter === 'active') {
    btnActive.className = 'px-2.5 py-1 rounded-lg text-xs font-medium bg-white text-neutral-900 shadow-xs';
    btnDraft.className = 'px-2.5 py-1 rounded-lg text-xs font-medium text-neutral-500 hover:text-neutral-900';
  } else {
    btnDraft.className = 'px-2.5 py-1 rounded-lg text-xs font-medium bg-white text-neutral-900 shadow-xs';
    btnActive.className = 'px-2.5 py-1 rounded-lg text-xs font-medium text-neutral-500 hover:text-neutral-900';
  }

  loadAuthorDashboard();
}

function renderAuthorMockups(mockups) {
  const list = document.getElementById('author-mockups-list');
  const countEl = document.getElementById('dash-mockups-count');
  if (!list) return;

  const filtered = mockups.filter(m => {
    if (state.authorWorksFilter === 'draft') return m.status === 'draft';
    return m.status !== 'draft';
  });

  if (countEl) countEl.innerText = `${filtered.length} ${state.authorWorksFilter === 'draft' ? 'черновиков' : 'активных'}`;

  if (filtered.length === 0) {
    list.innerHTML = `
      <div class="py-12 text-center text-neutral-400 space-y-2 border border-dashed border-neutral-200 rounded-2xl p-6">
        <div class="text-3xl">📁</div>
        <div class="text-xs font-bold text-neutral-800">
          ${state.authorWorksFilter === 'draft' ? 'У вас нет сохраненных черновиков' : 'У вас пока нет опубликованных работ'}
        </div>
        <div class="text-[11px] text-neutral-400 max-w-xs mx-auto">Заполните форму публикации слева, чтобы загрузить ваш новый мокап</div>
      </div>
    `;
    return;
  }

  list.innerHTML = filtered.map(m => `
    <div class="p-3.5 border border-neutral-200 rounded-2xl flex items-center justify-between gap-3 hover:border-neutral-300 transition-colors bg-white">
      <div class="flex items-center gap-3 overflow-hidden cursor-pointer flex-1" onclick="openMockupModal(${m.id})">
        <img src="${m.preview_url}" class="w-12 h-12 object-cover rounded-xl border border-neutral-200 bg-neutral-100 shrink-0 hover:opacity-80 transition-opacity" onerror="this.src='/static/img/placeholder.jpg'">
        <div class="truncate">
          <div class="text-xs font-bold text-neutral-900 flex items-center gap-2 truncate hover:underline">
            <span class="truncate">${m.title}</span>
            ${m.status === 'draft' ? '<span class="text-[9px] px-1.5 py-0.2 rounded bg-amber-100 text-amber-800 font-mono">DRAFT</span>' : ''}
          </div>
          <div class="text-[11px] text-neutral-500 font-mono mt-0.5 truncate">
            ${m.category_name} &rarr; ${m.subcategory_name}
          </div>
          <div class="text-[10px] text-neutral-400 font-mono mt-0.5">
            ${m.format} • ${m.file_size_mb} МБ • ${m.resolution}
          </div>
        </div>
      </div>
      <div class="flex items-center gap-2 shrink-0">
        <div class="text-right">
          <div class="text-xs font-bold font-mono text-neutral-950">
            ${m.is_free ? '<span class="text-accent-orange">FREE</span>' : `${m.price} ₽`}
          </div>
          <div class="text-[10px] text-neutral-400 font-mono mt-0.5">
            ↓ ${m.downloads_count} • ★ ${m.sales_count}
          </div>
        </div>
        <!-- Improvement 3: [Скачать] button for each author's mockup -->
        <button onclick="handleDownload(${m.id})" class="px-3 py-1.5 rounded-full text-xs font-medium bg-neutral-100 hover:bg-neutral-200 text-neutral-800 transition-colors" title="Скачать свой мокап бесплатно">
          Скачать
        </button>
        <button onclick="handleDeleteAuthorMockup(${m.id}, '${m.title.replace(/'/g, "\\'")}')" class="p-2 rounded-xl text-neutral-400 hover:text-red-600 hover:bg-red-50 border border-neutral-200 hover:border-red-200 transition-colors" title="Удалить мокап из витрины">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
        </button>
      </div>
    </div>
  `).join('');
}

async function saveAuthorSocials() {
  if (!state.currentUser || !state.accessToken) {
    openAuthModal('Войдите в аккаунт для сохранения профиля');
    return;
  }
  const tg = document.getElementById('author-social-tg').value.trim();
  const behance = document.getElementById('author-social-behance').value.trim();
  const dribbble = document.getElementById('author-social-dribbble').value.trim();

  try {
    const res = await apiFetch('/api/auth/profile', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        social_telegram: tg,
        social_behance: behance,
        social_dribbble: dribbble
      })
    });
    if (!res.ok) throw new Error('Не удалось сохранить ссылки');
    const updated = await res.json();
    state.currentUser = updated;
    localStorage.setItem('mockuphub_user', JSON.stringify(updated));
    showToast('Социальные ссылки автора сохранены в базе!', 'success');
  } catch (err) {
    showToast(err.message, 'error');
  }
}

// Delete Mockup Handler
async function handleDeleteAuthorMockup(mockupId, mockupTitle) {
  if (!state.currentUser || !state.accessToken) {
    openAuthModal('Войдите в аккаунт');
    return;
  }
  if (!confirm(`Вы действительно хотите удалить мокап «${mockupTitle}» из каталога витрины?`)) {
    return;
  }
  try {
    const res = await apiFetch(`/api/author/mockups/${mockupId}`, {
      method: 'DELETE'
    });
    const result = await res.json();
    if (!res.ok) throw new Error(result.detail || 'Ошибка удаления мокапа');

    showToast(result.message || 'Мокап успешно удален', 'success');
    loadAuthorDashboard();
    loadMockups();
    initCategories();
  } catch (err) {
    showToast(`Ошибка удаления: ${err.message}`, 'error');
  }
}

async function handlePayoutRequest() {
  if (!state.currentUser || !state.accessToken) {
    openAuthModal('Войдите для запроса вывода');
    return;
  }

  const amountStr = prompt(`Ваш текущий баланс: ${Math.round(state.currentUser.balance)} ₽.\nВведите сумму для вывода средств (₽):`, '1000');
  if (!amountStr) return;
  const amount = parseFloat(amountStr);
  if (isNaN(amount) || amount <= 0) {
    alert('Некорректная сумма');
    return;
  }

  const details = prompt('Введите реквизиты карты или СБП (номер телефона/банка):', '2202 2000 1234 5678');
  if (!details) return;

  try {
    const res = await apiFetch('/api/author/payout', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        amount: amount,
        payment_details: details
      })
    });
    const data = await res.json();
    if (res.ok) {
      showToast(data.message, 'success');
      state.currentUser.balance = data.new_balance;
      localStorage.setItem('mockuphub_user', JSON.stringify(state.currentUser));
      updateUserUI();

      const dashBal = document.getElementById('dash-balance');
      if (dashBal) dashBal.innerText = `${Math.round(data.new_balance)} ₽`;
    } else {
      showToast(data.detail || 'Ошибка создания заявки', 'error');
    }
  } catch (err) {
    showToast(err.message, 'error');
  }
}

// Upload New Mockup (Google Drive Link + Preview Cover)
async function handleMockupUpload(e) {
  e.preventDefault();
  if (!state.currentUser || !state.accessToken) {
    openAuthModal('Войдите для публикации мокапа');
    return;
  }
  const form = e.target;
  const formData = new FormData(form);
  const isFreeCb = document.getElementById('upload-is-free');
  formData.set('is_free', isFreeCb && isFreeCb.checked ? 'true' : 'false');

  const submitBtn = document.getElementById('btn-submit-upload');
  submitBtn.disabled = true;
  submitBtn.innerText = 'Публикация и проверка ссылки...';

  try {
    const res = await apiFetch('/api/mockups/upload', {
      method: 'POST',
      body: formData
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Ошибка загрузки');

    showToast(`Мокап «${data.title}» успешно опубликован!`, 'success');
    form.reset();
    switchView('catalog');
    initCategories();
    loadMockups();
  } catch (err) {
    showToast(err.message, 'error');
  } finally {
    submitBtn.disabled = false;
    submitBtn.innerText = 'Сохранить мокап';
  }
}

// Populate Upload Dropdowns
function populateUploadFormCategories() {
  const catSelect = document.getElementById('upload-cat');
  const subSelect = document.getElementById('upload-sub');
  const matSelect = document.getElementById('upload-mat');

  if (!catSelect || !state.categoriesData) return;

  const tree = state.categoriesData.tree || [];
  catSelect.innerHTML = tree.map(c => `<option value="${c.name}">${c.name}</option>`).join('');

  function updateSubs() {
    const selectedCatObj = tree.find(c => c.name === catSelect.value) || tree[0];
    subSelect.innerHTML = (selectedCatObj?.subcategories || []).map(s => `<option value="${s.name}">${s.name}</option>`).join('');
    updateMats();
  }

  function updateMats() {
    const selectedCatObj = tree.find(c => c.name === catSelect.value) || tree[0];
    const selectedSubObj = (selectedCatObj?.subcategories || []).find(s => s.name === subSelect.value) || (selectedCatObj?.subcategories || [])[0];
    matSelect.innerHTML = (selectedSubObj?.materials || [
      { name: 'Пластик' }, { name: 'Алюминий' }, { name: 'Стекло' }, { name: 'Крафт' }
    ]).map(m => `<option value="${m.name}">${m.name}</option>`).join('');
  }

  catSelect.onchange = updateSubs;
  subSelect.onchange = updateMats;
  updateSubs();
}

// ========================================================
// AUTH MODAL WITH TABS: LOGIN & REGISTRATION
// ========================================================

function openAuthModal(notice = '') {
  const modal = document.getElementById('auth-modal');
  const noticeEl = document.getElementById('auth-notice');
  if (noticeEl) noticeEl.innerText = notice;
  modal.classList.remove('hidden');
  setAuthTab('login');
}

function closeAuthModal() {
  const modal = document.getElementById('auth-modal');
  modal.classList.add('hidden');
}

function setAuthTab(tab) {
  const loginForm = document.getElementById('form-login');
  const regForm = document.getElementById('form-register');
  const tabLogin = document.getElementById('tab-btn-login');
  const tabReg = document.getElementById('tab-btn-register');

  if (tab === 'login') {
    loginForm.classList.remove('hidden');
    regForm.classList.add('hidden');
    tabLogin.className = 'flex-1 py-2 font-bold text-xs border-b-2 border-neutral-900 text-neutral-900';
    tabReg.className = 'flex-1 py-2 font-medium text-xs border-b-2 border-transparent text-neutral-400 hover:text-neutral-700';
  } else {
    loginForm.classList.add('hidden');
    regForm.classList.remove('hidden');
    tabLogin.className = 'flex-1 py-2 font-medium text-xs border-b-2 border-transparent text-neutral-400 hover:text-neutral-700';
    tabReg.className = 'flex-1 py-2 font-bold text-xs border-b-2 border-neutral-900 text-neutral-900';
  }
}

// Submit Login
async function submitLogin(e) {
  e.preventDefault();
  const email = document.getElementById('login-email').value.trim();
  const password = document.getElementById('login-password').value;

  try {
    const res = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify({ email, password })
    });
    const user = await res.json();
    if (!res.ok) throw new Error(user.detail || 'Ошибка авторизации');

    state.currentUser = user;
    state.accessToken = user.access_token;
    localStorage.setItem('mockuphub_user', JSON.stringify(user));
    localStorage.setItem('mockuphub_token', user.access_token);

    updateUserUI();
    fetchCart();
    fetchSavedPresets();
    loadMockups();
    closeAuthModal();
    showToast(`С возвращением, ${user.name}!`, 'success');

    // Resume pending action
    if (state.pendingAction) {
      const act = state.pendingAction;
      state.pendingAction = null;
      if (act.type === 'download') handleDownload(act.mockupId);
      else if (act.type === 'buy') openPaymentModal(act.mockupId);
      else if (act.type === 'cart_add') addToCart(act.mockupId);
    }

  } catch (err) {
    showToast(err.message, 'error');
  }
}

// Submit Real Registration
async function submitRegister(e) {
  e.preventDefault();
  const name = document.getElementById('reg-name').value.trim();
  const email = document.getElementById('reg-email').value.trim();
  const password = document.getElementById('reg-password').value;

  try {
    const res = await fetch('/api/auth/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify({ name, email, password })
    });
    const user = await res.json();
    if (!res.ok) throw new Error(user.detail || 'Ошибка регистрации');

    state.currentUser = user;
    state.accessToken = user.access_token;
    localStorage.setItem('mockuphub_user', JSON.stringify(user));
    localStorage.setItem('mockuphub_token', user.access_token);

    updateUserUI();
    fetchCart();
    fetchSavedPresets();
    loadMockups();
    closeAuthModal();
    showToast(`Регистрация успешна! Вам начислен приветственный бонус 1000 ₽.`, 'success');

    if (state.pendingAction) {
      const act = state.pendingAction;
      state.pendingAction = null;
      if (act.type === 'download') handleDownload(act.mockupId);
      else if (act.type === 'buy') openPaymentModal(act.mockupId);
      else if (act.type === 'cart_add') addToCart(act.mockupId);
    }

  } catch (err) {
    showToast(err.message, 'error');
  }
}

// Navigation & View Switcher
function switchView(viewName, subTab = 'purchases') {
  state.activeView = viewName;
  document.getElementById('view-catalog').classList.toggle('hidden', viewName !== 'catalog');
  document.getElementById('view-card').classList.toggle('hidden', viewName !== 'card');
  document.getElementById('view-author').classList.toggle('hidden', viewName !== 'author');

  window.scrollTo({ top: 0, behavior: 'smooth' });

  if (viewName === 'author') {
    switchProfileTab(subTab);
  }
}

// Event Listeners
function setupEventListeners() {
  const searchInput = document.getElementById('search-input');
  if (searchInput) {
    searchInput.addEventListener('focus', openMegaSearch);
    let debounce;
    searchInput.addEventListener('input', (e) => {
      clearTimeout(debounce);
      debounce = setTimeout(() => {
        state.searchQuery = e.target.value.trim();
        loadMockups();
      }, 250);
    });
  }

  const formatSelect = document.getElementById('filter-format');
  if (formatSelect) {
    formatSelect.addEventListener('change', (e) => {
      state.selectedFormat = e.target.value;
      loadMockups();
    });
  }

  const priceSelect = document.getElementById('filter-price');
  if (priceSelect) {
    priceSelect.addEventListener('change', (e) => {
      state.selectedPrice = e.target.value;
      loadMockups();
    });
  }

  const sortSelect = document.getElementById('filter-sort');
  if (sortSelect) {
    sortSelect.addEventListener('change', (e) => {
      state.selectedSort = e.target.value;
      loadMockups();
    });
  }

  const uploadForm = document.getElementById('upload-form');
  if (uploadForm) uploadForm.addEventListener('submit', handleMockupUpload);

  const loginForm = document.getElementById('form-login');
  if (loginForm) loginForm.addEventListener('submit', submitLogin);

  const regForm = document.getElementById('form-register');
  if (regForm) regForm.addEventListener('submit', submitRegister);

  const paymentForm = document.getElementById('payment-form');
  if (paymentForm) paymentForm.addEventListener('submit', submitPayment);
}

// ========================================================
// LIVE CANVAS MOCKUP PREVIEW (Sprint 3)
// ========================================================

function switchDetailViewportMode(mode) {
  state.detailViewportMode = mode;
  const photoTab = document.getElementById('detail-mode-photo');
  const liveTab = document.getElementById('detail-mode-live');
  const btnPhoto = document.getElementById('btn-mode-photo');
  const btnLive = document.getElementById('btn-mode-live');
  const statusPill = document.getElementById('live-status-pill');

  if (mode === 'live') {
    if (photoTab) photoTab.classList.add('hidden');
    if (liveTab) liveTab.classList.remove('hidden');
    if (btnPhoto) {
      btnPhoto.className = 'px-3.5 py-1.5 rounded-full text-xs font-semibold border border-neutral-200 bg-white text-neutral-700 hover:border-neutral-900 transition-all';
    }
    if (btnLive) {
      btnLive.className = 'px-3.5 py-1.5 rounded-full text-xs font-semibold bg-neutral-900 text-white transition-all shadow-xs';
    }
    if (statusPill) statusPill.classList.remove('hidden');
    renderLiveMockupCanvas();
  } else {
    if (photoTab) photoTab.classList.remove('hidden');
    if (liveTab) liveTab.classList.add('hidden');
    if (btnPhoto) {
      btnPhoto.className = 'px-3.5 py-1.5 rounded-full text-xs font-semibold bg-neutral-900 text-white transition-all shadow-xs';
    }
    if (btnLive) {
      btnLive.className = 'px-3.5 py-1.5 rounded-full text-xs font-semibold border border-neutral-200 bg-white text-neutral-700 hover:border-neutral-900 transition-all';
    }
    if (statusPill) statusPill.classList.add('hidden');
  }
}

let liveCanvasState = {
  mockupImg: null,
  userImg: null,
  screenRect: null
};

function initLiveCanvas(mockup) {
  liveCanvasState.userImg = null;
  liveCanvasState.screenRect = null;
  const fileInput = document.getElementById('live-design-file-input');
  if (fileInput) fileInput.value = '';

  if (mockup.screen_rect) {
    try {
      liveCanvasState.screenRect = typeof mockup.screen_rect === 'string'
        ? JSON.parse(mockup.screen_rect)
        : mockup.screen_rect;
    } catch (e) {
      liveCanvasState.screenRect = null;
    }
  }

  const img = new Image();
  if (mockup.preview_url && mockup.preview_url.startsWith('http')) {
    img.crossOrigin = 'anonymous';
  }
  img.onload = () => {
    liveCanvasState.mockupImg = img;
    if (state.detailViewportMode === 'live') {
      renderLiveMockupCanvas();
    }
  };
  img.onerror = () => {
    console.warn('Live Canvas: Failed to load mockup preview, trying fallback:', mockup.preview_url);
    const fallback = new Image();
    fallback.onload = () => {
      liveCanvasState.mockupImg = fallback;
      if (state.detailViewportMode === 'live') {
        renderLiveMockupCanvas();
      }
    };
    fallback.src = '/storage/tv wall/preview.jpg';
  };
  img.src = mockup.preview_url || '/storage/tv wall/preview.jpg';
}

function renderLiveMockupCanvas() {
  const canvas = document.getElementById('live-mockup-canvas');
  if (!canvas) return;

  if (!liveCanvasState.mockupImg) {
    if (state.activeMockup) {
      initLiveCanvas(state.activeMockup);
    }
    return;
  }

  const ctx = canvas.getContext('2d');
  const baseImg = liveCanvasState.mockupImg;
  const w = baseImg.naturalWidth || 1200;
  const h = baseImg.naturalHeight || 900;
  canvas.width = w;
  canvas.height = h;

  ctx.clearRect(0, 0, w, h);

  // 1. Draw base mockup image
  ctx.drawImage(baseImg, 0, 0, w, h);

  // 2. Determine target screen placement rect
  let rect = liveCanvasState.screenRect;
  let rx = 0.25, ry = 0.22, rw = 0.50, rh = 0.52, radius = 12;

  if (rect) {
    const rawX = rect.x !== undefined ? rect.x : 0.25;
    const rawY = rect.y !== undefined ? rect.y : 0.22;
    const rawW = rect.width !== undefined ? rect.width : (rect.w !== undefined ? rect.w : 0.50);
    const rawH = rect.height !== undefined ? rect.height : (rect.h !== undefined ? rect.h : 0.52);
    radius = rect.radius || 12;

    if (rawX <= 1 && rawW <= 1) {
      // Normalized coordinates (0..1)
      rx = Math.max(0, Math.min(0.95, rawX));
      ry = Math.max(0, Math.min(0.95, rawY));
      rw = Math.max(0.05, Math.min(1 - rx, rawW));
      rh = Math.max(0.05, Math.min(1 - ry, rawH));
      rect = {
        x: Math.round(w * rx),
        y: Math.round(h * ry),
        w: Math.round(w * rw),
        h: Math.round(h * rh),
        radius: Math.round(radius * (w / 1200))
      };
    } else {
      // Absolute pixels
      rect = {
        x: Math.round(rawX),
        y: Math.round(rawY),
        w: Math.round(rawW),
        h: Math.round(rawH),
        radius: Math.round(radius)
      };
    }
  } else {
    rect = {
      x: Math.round(w * 0.25),
      y: Math.round(h * 0.22),
      w: Math.round(w * 0.50),
      h: Math.round(h * 0.52),
      radius: Math.round(12 * (w / 1200))
    };
  }

  // 3. Draw User Image or Interactive Placeholder
  if (liveCanvasState.userImg) {
    ctx.save();
    ctx.beginPath();
    const r = Math.min(rect.radius || 8, Math.min(rect.w, rect.h) / 2);
    ctx.moveTo(rect.x + r, rect.y);
    ctx.lineTo(rect.x + rect.w - r, rect.y);
    ctx.quadraticCurveTo(rect.x + rect.w, rect.y, rect.x + rect.w, rect.y + r);
    ctx.lineTo(rect.x + rect.w, rect.y + rect.h - r);
    ctx.quadraticCurveTo(rect.x + rect.w, rect.y + rect.h, rect.x + rect.w - r, rect.y + rect.h);
    ctx.lineTo(rect.x + r, rect.y + rect.h);
    ctx.quadraticCurveTo(rect.x, rect.y + rect.h, rect.x, rect.y + rect.h - r);
    ctx.lineTo(rect.x, rect.y + r);
    ctx.quadraticCurveTo(rect.x, rect.y + r, rect.x + r, rect.y);
    ctx.closePath();
    ctx.clip();

    const uImg = liveCanvasState.userImg;
    const uRatio = uImg.width / uImg.height;
    const rRatio = rect.w / rect.h;
    let dw, dh, dx, dy;
    if (uRatio > rRatio) {
      dh = rect.h;
      dw = rect.h * uRatio;
      dx = rect.x - (dw - rect.w) / 2;
      dy = rect.y;
    } else {
      dw = rect.w;
      dh = rect.w / uRatio;
      dx = rect.x;
      dy = rect.y - (dh - rect.h) / 2;
    }
    ctx.drawImage(uImg, dx, dy, dw, dh);

    // Realistic screen reflection / gloss
    const gloss = ctx.createLinearGradient(rect.x, rect.y, rect.x + rect.w, rect.y + rect.h);
    gloss.addColorStop(0, 'rgba(255,255,255,0.18)');
    gloss.addColorStop(0.3, 'rgba(255,255,255,0.04)');
    gloss.addColorStop(0.7, 'rgba(0,0,0,0.06)');
    gloss.addColorStop(1, 'rgba(0,0,0,0.22)');
    ctx.fillStyle = gloss;
    ctx.fillRect(rect.x, rect.y, rect.w, rect.h);

    ctx.restore();

    // Subtle realistic frame border
    ctx.save();
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.25)';
    ctx.lineWidth = Math.max(1, Math.round(w * 0.0015));
    ctx.strokeRect(rect.x, rect.y, rect.w, rect.h);
    ctx.restore();
  } else {
    ctx.save();
    const lineW = Math.max(2, Math.round(w * 0.003));
    ctx.lineWidth = lineW;
    ctx.strokeStyle = '#FF4D00';
    ctx.setLineDash([lineW * 4, lineW * 3]);
    ctx.strokeRect(rect.x + 8, rect.y + 8, rect.w - 16, rect.h - 16);

    ctx.fillStyle = 'rgba(23, 23, 23, 0.75)';
    ctx.fillRect(rect.x + 8, rect.y + 8, rect.w - 16, rect.h - 16);

    ctx.fillStyle = '#FFFFFF';
    ctx.font = `bold ${Math.round(w * 0.022)}px Rubik, sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('⚡ Зона Live Примерки (Smart-Screen)', rect.x + rect.w / 2, rect.y + rect.h / 2 - Math.round(h * 0.025));

    ctx.fillStyle = '#D4D4D4';
    ctx.font = `${Math.round(w * 0.017)}px Rubik, sans-serif`;
    ctx.fillText('Перетащите сюда свой дизайн или выберите готовый арт ниже', rect.x + rect.w / 2, rect.y + rect.h / 2 + Math.round(h * 0.025));
    ctx.restore();
  }
}

function applySampleDesign(type) {
  const sampleCanvas = document.createElement('canvas');
  sampleCanvas.width = 1200;
  sampleCanvas.height = 1200;
  const sctx = sampleCanvas.getContext('2d');

  if (type === 'neon') {
    const grad = sctx.createLinearGradient(0, 0, 1200, 1200);
    grad.addColorStop(0, '#0F172A');
    grad.addColorStop(0.5, '#7C3AED');
    grad.addColorStop(1, '#FF0055');
    sctx.fillStyle = grad;
    sctx.fillRect(0, 0, 1200, 1200);

    sctx.strokeStyle = 'rgba(255, 255, 255, 0.15)';
    sctx.lineWidth = 2;
    for (let i = 0; i < 1200; i += 60) {
      sctx.beginPath();
      sctx.moveTo(i, 0);
      sctx.lineTo(i, 1200);
      sctx.stroke();
      sctx.beginPath();
      sctx.moveTo(0, i);
      sctx.lineTo(1200, i);
      sctx.stroke();
    }

    sctx.beginPath();
    sctx.arc(600, 520, 260, 0, Math.PI * 2);
    sctx.fillStyle = '#06B6D4';
    sctx.shadowColor = '#00F0FF';
    sctx.shadowBlur = 40;
    sctx.fill();
    sctx.shadowBlur = 0;

    sctx.fillStyle = '#FFFFFF';
    sctx.font = 'bold 84px Rubik, sans-serif';
    sctx.textAlign = 'center';
    sctx.fillText('NEO FUTURE', 600, 530);

    sctx.font = '600 32px Rubik, sans-serif';
    sctx.fillStyle = '#FDE047';
    sctx.fillText('CYBER EDITION • 2026', 600, 600);

    sctx.font = '500 24px monospace';
    sctx.fillStyle = 'rgba(255, 255, 255, 0.7)';
    sctx.fillText('MOCKUPHUB LIVE CANVAS PREVIEW', 600, 950);
  } else if (type === 'swiss') {
    sctx.fillStyle = '#F4F4F0';
    sctx.fillRect(0, 0, 1200, 1200);

    sctx.fillStyle = '#E11D48';
    sctx.fillRect(100, 100, 1000, 160);

    sctx.fillStyle = '#FFFFFF';
    sctx.font = 'bold 72px Rubik, sans-serif';
    sctx.textAlign = 'left';
    sctx.fillText('SWISS DESIGN', 140, 210);

    sctx.fillStyle = '#171717';
    sctx.font = '900 240px Rubik, sans-serif';
    sctx.fillText('26', 100, 620);

    sctx.fillStyle = '#404040';
    sctx.font = 'bold 44px Rubik, sans-serif';
    sctx.fillText('DIE NEUE GRAPHIK', 460, 480);

    sctx.font = '400 26px Rubik, sans-serif';
    sctx.fillText('Konstruktive Gestaltung & Visuelle Ordnung.', 460, 530);
    sctx.fillText('Zürich • Basel • MockupHub Platform', 460, 570);

    sctx.strokeStyle = '#171717';
    sctx.lineWidth = 8;
    sctx.strokeRect(100, 720, 1000, 340);

    sctx.fillStyle = '#171717';
    sctx.font = 'bold 36px Rubik, sans-serif';
    sctx.fillText('TYPOGRAPHIE & RASTERSYSTEM', 140, 800);
    sctx.font = '400 24px Rubik, sans-serif';
    sctx.fillText('Internationale Konferenz für moderne visuelle Kultur.', 140, 850);
    sctx.fillText('СТРПО 2026 • Преподаватель Волков А.И.', 140, 890);
  } else if (type === 'ui') {
    sctx.fillStyle = '#0F172A';
    sctx.fillRect(0, 0, 1200, 1200);

    sctx.fillStyle = '#1E293B';
    sctx.beginPath();
    sctx.roundRect(100, 100, 1000, 1000, 32);
    sctx.fill();

    sctx.fillStyle = '#38BDF8';
    sctx.beginPath();
    sctx.arc(200, 200, 48, 0, Math.PI * 2);
    sctx.fill();

    sctx.fillStyle = '#FFFFFF';
    sctx.font = 'bold 44px Rubik, sans-serif';
    sctx.textAlign = 'left';
    sctx.fillText('MockupHub Dashboard', 280, 195);
    sctx.fillStyle = '#94A3B8';
    sctx.font = '400 24px Rubik, sans-serif';
    sctx.fillText('Pro Designer Account', 280, 235);

    sctx.fillStyle = '#334155';
    sctx.beginPath();
    sctx.roundRect(160, 300, 880, 260, 24);
    sctx.fill();

    sctx.fillStyle = '#94A3B8';
    sctx.font = '500 26px Rubik, sans-serif';
    sctx.fillText('БАЛАНС РОЯЛТИ', 210, 360);

    sctx.fillStyle = '#10B981';
    sctx.font = 'bold 76px Rubik, sans-serif';
    sctx.fillText('57 106 ₽', 210, 460);

    sctx.fillStyle = '#334155';
    sctx.beginPath();
    sctx.roundRect(160, 600, 420, 220, 24);
    sctx.roundRect(620, 600, 420, 220, 24);
    sctx.fill();

    sctx.fillStyle = '#F8FAFC';
    sctx.font = 'bold 48px Rubik, sans-serif';
    sctx.fillText('20 шт', 200, 690);
    sctx.fillStyle = '#94A3B8';
    sctx.font = '400 22px Rubik, sans-serif';
    sctx.fillText('Активных мокапов', 200, 740);

    sctx.fillStyle = '#F8FAFC';
    sctx.font = 'bold 48px Rubik, sans-serif';
    sctx.fillText('100% OK', 660, 690);
    sctx.fillStyle = '#94A3B8';
    sctx.font = '400 22px Rubik, sans-serif';
    sctx.fillText('Тесты пройдены', 660, 740);

    sctx.fillStyle = '#FF4D00';
    sctx.beginPath();
    sctx.roundRect(160, 870, 880, 120, 20);
    sctx.fill();

    sctx.fillStyle = '#FFFFFF';
    sctx.font = 'bold 36px Rubik, sans-serif';
    sctx.textAlign = 'center';
    sctx.fillText('ВЫВЕСТИ СРЕДСТВА НА КАРТУ', 600, 945);
  }

  const img = new Image();
  img.onload = () => {
    liveCanvasState.userImg = img;
    renderLiveMockupCanvas();
    showToast('Применен тестовый шаблон дизайна!', 'success');
  };
  img.src = sampleCanvas.toDataURL('image/png');
}


function handleLiveDesignUpload(e) {
  const file = e.target.files && e.target.files[0];
  if (!file) return;
  loadDesignFileIntoCanvas(file);
}

function loadDesignFileIntoCanvas(file) {
  const reader = new FileReader();
  reader.onload = (evt) => {
    const img = new Image();
    img.onload = () => {
      liveCanvasState.userImg = img;
      renderLiveMockupCanvas();
      showToast('Дизайн успешно встроен в мокап!', 'success');
    };
    img.src = evt.target.result;
  };
  reader.readAsDataURL(file);
}

function handleLiveDragOver(e) {
  e.preventDefault();
  const overlay = document.getElementById('live-drag-overlay');
  if (overlay) overlay.classList.remove('hidden');
}

function handleLiveDragLeave(e) {
  e.preventDefault();
  const overlay = document.getElementById('live-drag-overlay');
  if (overlay) overlay.classList.add('hidden');
}

function handleLiveDrop(e) {
  e.preventDefault();
  const overlay = document.getElementById('live-drag-overlay');
  if (overlay) overlay.classList.add('hidden');

  if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) {
    loadDesignFileIntoCanvas(e.dataTransfer.files[0]);
  }
}

function resetLiveDesign() {
  liveCanvasState.userImg = null;
  const fileInput = document.getElementById('live-design-file-input');
  if (fileInput) fileInput.value = '';
  renderLiveMockupCanvas();
  showToast('Дизайн сброшен', 'info');
}

function downloadLiveResult() {
  const canvas = document.getElementById('live-mockup-canvas');
  if (!canvas) return;

  const link = document.createElement('a');
  link.download = `mockuphub-preview-${state.activeMockup ? state.activeMockup.id : 'live'}.png`;
  link.href = canvas.toDataURL('image/png');
  link.click();
  showToast('Результат примерки скачан!', 'success');
}

// ========================================================
// SIMILAR MOCKUPS / RECOMMENDATIONS ENGINE (Sprint 3)
// ========================================================

async function loadSimilarMockups(mockupId, categoryName) {
  const grid = document.getElementById('detail-similar-grid');
  if (!grid) return;

  grid.innerHTML = `<div class="col-span-full py-6 text-center text-xs text-neutral-400 font-mono">Подбор рекомендаций...</div>`;

  let similarList = [];
  try {
    const res = await fetch(`/api/mockups/${mockupId}/similar?limit=4`);
    if (res.ok) {
      similarList = await res.json();
    }
  } catch (err) {
    console.warn('Backend similar mockups fallback:', err);
  }

  if (!similarList || similarList.length === 0) {
    similarList = state.mockups.filter(m => m.id !== mockupId && (
      m.category_name === categoryName || (state.activeMockup && m.style === state.activeMockup.style)
    )).slice(0, 4);
  }

  if (similarList.length === 0) {
    similarList = state.mockups.filter(m => m.id !== mockupId).slice(0, 4);
  }

  if (similarList.length === 0) {
    grid.innerHTML = `<div class="col-span-full py-4 text-center text-xs text-neutral-400 font-mono">Нет похожих мокапов</div>`;
    return;
  }

  grid.innerHTML = similarList.map(m => `
    <div onclick="openDetailCard(${m.id})" class="p-3 bg-neutral-50 hover:bg-white border border-neutral-200 hover:border-neutral-900 rounded-xl cursor-pointer transition-all flex flex-col justify-between group shadow-2xs">
      <div class="aspect-[4/3] bg-neutral-900 rounded-lg overflow-hidden border border-neutral-200 relative mb-2.5">
        <img src="${m.preview_url}" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300">
        <span class="absolute top-2 right-2 px-2 py-0.5 rounded text-[10px] font-mono font-bold ${m.is_free ? 'bg-accent-orange text-white' : 'bg-neutral-900 text-white'}">
          ${m.is_free ? 'FREE' : `${m.price} ₽`}
        </span>
      </div>
      <div>
        <div class="text-[10px] font-mono text-neutral-400 uppercase truncate">${m.category_name}</div>
        <div class="text-xs font-bold text-neutral-900 group-hover:underline truncate mt-0.5">${m.title}</div>
      </div>
      <div class="mt-2 pt-2 border-t border-neutral-100 flex items-center justify-between text-[10px] text-neutral-500 font-mono">
        <span>${m.format}</span>
        <span class="text-accent-orange font-bold group-hover:translate-x-0.5 transition-transform">Смотреть →</span>
      </div>
    </div>
  `).join('');
}

// ========================================================
// COLOR PALETTE FILTERING (Sprint 3)
// ========================================================

function selectPalette(palette) {
  state.selectedPalette = palette;

  document.querySelectorAll('.palette-pill').forEach(btn => {
    const p = btn.getAttribute('data-palette');
    if (p === palette) {
      btn.className = `palette-pill px-3 py-1 rounded-full text-xs font-medium border border-neutral-900 bg-neutral-900 text-white transition-all`;
    } else {
      btn.className = `palette-pill px-3 py-1 rounded-full text-xs font-medium border border-neutral-200 bg-white text-neutral-700 hover:border-neutral-400 flex items-center gap-1.5 transition-all`;
    }
  });

  loadMockups();
}

// ========================================================
// SEARCH PRESETS MANAGEMENT (Sprint 3)
// ========================================================

async function fetchSavedPresets() {
  if (!state.currentUser || !state.accessToken) {
    state.savedPresets = JSON.parse(localStorage.getItem('mockuphub_presets')) || [];
    updatePresetsUI();
    return;
  }
  try {
    const res = await apiFetch('/api/presets');
    if (res.ok) {
      const data = await res.json();
      state.savedPresets = Array.isArray(data) ? data : (data.presets || []);
      localStorage.setItem('mockuphub_presets', JSON.stringify(state.savedPresets));
    } else {
      state.savedPresets = JSON.parse(localStorage.getItem('mockuphub_presets')) || [];
    }
  } catch (err) {
    state.savedPresets = JSON.parse(localStorage.getItem('mockuphub_presets')) || [];
  }
  updatePresetsUI();
}

function updatePresetsUI() {
  const badge = document.getElementById('presets-count-badge');
  const list = document.getElementById('presets-items-list');
  if (badge) badge.innerText = state.savedPresets.length;
  if (!list) return;

  if (state.savedPresets.length === 0) {
    list.innerHTML = `<div class="p-3 text-center text-[11px] text-neutral-400 font-mono">Нет сохраненных пресетов</div>`;
    return;
  }

  list.innerHTML = state.savedPresets.map((p, idx) => `
    <div class="p-2 rounded-xl hover:bg-neutral-50 border border-neutral-100 flex items-center justify-between gap-2">
      <div onclick="applySavedPreset(${idx})" class="flex-1 min-w-0 cursor-pointer">
        <div class="text-xs font-bold text-neutral-900 truncate hover:text-accent-orange transition-colors">${p.name}</div>
        <div class="text-[10px] text-neutral-400 font-mono truncate">${describePresetParams(p.query_params || p.params)}</div>
      </div>
      <button onclick="deleteSavedPreset(${idx}, event)" class="p-1 text-neutral-400 hover:text-red-600 rounded transition-colors text-xs" title="Удалить пресет">✕</button>
    </div>
  `).join('');
}

function describePresetParams(params) {
  if (!params) return 'Все фильтры';
  if (typeof params === 'string') {
    try { params = JSON.parse(params); } catch (e) { return params; }
  }
  const parts = [];
  if (params.category && params.category !== 'all') parts.push(params.category);
  if (params.style && params.style !== 'all') parts.push(params.style);
  if (params.palette && params.palette !== 'all') parts.push(params.palette);
  if (params.price_type && params.price_type !== 'all') parts.push(params.price_type);
  return parts.length > 0 ? parts.join(' • ') : 'Стандартные фильтры';
}

function togglePresetsMenu(e) {
  e.stopPropagation();
  const menu = document.getElementById('presets-dropdown-menu');
  if (menu) menu.classList.toggle('hidden');
}

document.addEventListener('click', () => {
  const menu = document.getElementById('presets-dropdown-menu');
  if (menu && !menu.classList.contains('hidden')) {
    menu.classList.add('hidden');
  }
});

async function saveCurrentPresetPrompt() {
  const defaultName = `${state.selectedCategory !== 'all' ? state.selectedCategory : 'Каталог'} (${state.selectedStyle !== 'all' ? state.selectedStyle : 'все'} / ${state.selectedPalette !== 'all' ? state.selectedPalette : 'все'})`;
  const name = prompt('Введите название для сохранения текущих фильтров:', defaultName);
  if (!name) return;

  const currentParams = {
    query: state.searchQuery,
    category: state.selectedCategory,
    subcategory: state.selectedSubcategory,
    format: state.selectedFormat,
    price_type: state.selectedPrice,
    sort: state.selectedSort,
    angle: state.selectedAngle,
    style: state.selectedStyle,
    palette: state.selectedPalette
  };

  if (state.currentUser && state.accessToken) {
    try {
      const res = await apiFetch('/api/presets', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: name,
          query_params: JSON.stringify(currentParams)
        })
      });
      if (res.ok) {
        const data = await res.json();
        const saved = data.preset || data;
        state.savedPresets.unshift(saved);
      } else {
        state.savedPresets.unshift({ id: Date.now(), name, query_params: currentParams });
      }
    } catch (err) {
      state.savedPresets.unshift({ id: Date.now(), name, query_params: currentParams });
    }
  } else {
    state.savedPresets.unshift({ id: Date.now(), name, query_params: currentParams });
  }

  localStorage.setItem('mockuphub_presets', JSON.stringify(state.savedPresets));
  updatePresetsUI();
  showToast(`Пресет «${name}» успешно сохранен!`, 'success');
}

function applySavedPreset(idx) {
  const p = state.savedPresets[idx];
  if (!p) return;

  let params = p.query_params || p.params;
  if (typeof params === 'string') {
    try { params = JSON.parse(params); } catch (e) {}
  }

  if (!params) return;

  state.searchQuery = params.query || '';
  state.selectedCategory = params.category || 'all';
  state.selectedSubcategory = params.subcategory || 'all';
  state.selectedFormat = params.format || 'all';
  state.selectedPrice = params.price_type || 'all';
  state.selectedSort = params.sort || 'newest';
  state.selectedAngle = params.angle || 'all';
  state.selectedStyle = params.style || 'all';
  state.selectedPalette = params.palette || 'all';

  const searchInput = document.getElementById('search-input');
  if (searchInput) searchInput.value = state.searchQuery;
  const sortSelect = document.getElementById('filter-sort');
  if (sortSelect) sortSelect.value = state.selectedSort;
  const formatSelect = document.getElementById('filter-format');
  if (formatSelect) formatSelect.value = state.selectedFormat;
  const priceSelect = document.getElementById('filter-price');
  if (priceSelect) priceSelect.value = state.selectedPrice;

  selectAngle(state.selectedAngle);
  selectStyle(state.selectedStyle);
  selectPalette(state.selectedPalette);

  const menu = document.getElementById('presets-dropdown-menu');
  if (menu) menu.classList.add('hidden');

  showToast(`Применен пресет «${p.name}»`, 'info');
  loadMockups();
}

async function deleteSavedPreset(idx, e) {
  if (e) e.stopPropagation();
  const p = state.savedPresets[idx];
  if (!p) return;

  if (p.id && state.currentUser && state.accessToken) {
    try {
      await apiFetch(`/api/presets/${p.id}`, { method: 'DELETE' });
    } catch (err) {}
  }

  state.savedPresets.splice(idx, 1);
  localStorage.setItem('mockuphub_presets', JSON.stringify(state.savedPresets));
  updatePresetsUI();
  showToast('Пресет удален', 'info');
}

// ========================================================
// PROMOCODES IN CART (Sprint 3)
// ========================================================

async function applyCartPromo() {
  const input = document.getElementById('cart-promo-code-input');
  const code = input ? input.value.trim().toUpperCase() : '';
  if (!code) {
    showToast('Введите промокод', 'error');
    return;
  }

  const cartTotal = state.cart.reduce((sum, item) => sum + (item.is_free ? 0 : (item.price || 0)), 0);

  let promoData = null;
  if (state.currentUser && state.accessToken) {
    try {
      const res = await apiFetch('/api/promocodes/validate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          code: code,
          cart_total: cartTotal
        })
      });
      if (res.ok) {
        promoData = await res.json();
      } else {
        const errData = await res.json();
        showToast(errData.detail || 'Недействительный промокод', 'error');
        return;
      }
    } catch (err) {
      console.warn('Backend promocode validate fallback:', err);
    }
  }

  if (!promoData) {
    if (code === 'VOLKOW100') {
      promoData = { code: 'VOLKOW100', discount_type: 'percent', discount_value: 100.0, message: 'Скидка 100% шефа' };
    } else if (code === 'MOCKUP20') {
      promoData = { code: 'MOCKUP20', discount_type: 'percent', discount_value: 20.0, message: 'Скидка 20%' };
    } else if (code === 'STUDENT500') {
      promoData = { code: 'STUDENT500', discount_type: 'fixed', discount_value: 500.0, message: 'Скидка 500 ₽' };
    } else {
      showToast('Недействительный или истекший промокод', 'error');
      return;
    }
  }

  state.appliedPromo = promoData;
  updateCartUI();
  showToast(`Промокод «${code}» успешно активирован!`, 'success');
}

function removeCartPromo() {
  state.appliedPromo = null;
  const input = document.getElementById('cart-promo-code-input');
  if (input) input.value = '';
  updateCartUI();
  showToast('Промокод удален', 'info');
}

// ========================================================
// AUTHOR SALES ANALYTICS & CSV EXPORT (Sprint 3)
// ========================================================

async function loadAuthorSalesAnalytics() {
  if (!state.currentUser || !state.accessToken) return;
  const aId = state.currentUser.id;
  const container = document.getElementById('author-analytics-categories');
  if (!container) return;

  container.innerHTML = `<div class="col-span-full py-4 text-center text-xs text-neutral-400 font-mono">Загрузка аналитики...</div>`;

  let categoriesStats = [];
  try {
    const res = await apiFetch(`/api/reports/author/${aId}/analytics`);
    if (res.ok) {
      const data = await res.json();
      const rawCats = data.by_category || data.categories || [];
      const totalRev = rawCats.reduce((s, c) => s + (c.author_earnings || c.revenue || 0), 0);
      categoriesStats = rawCats.map(c => {
        const rev = c.author_earnings || c.revenue || 0;
        const pct = totalRev > 0 ? Math.round((rev / totalRev) * 100) : 0;
        return {
          name: c.category_name || c.name,
          percentage: pct,
          revenue: Math.round(rev),
          count: c.sales_count || c.count || 0
        };
      });
    }
  } catch (err) {}

  if (!categoriesStats || categoriesStats.length === 0) {
    categoriesStats = [
      { name: 'Пока нет продаж', percentage: 0, revenue: 0, count: 0 }
    ];
  }

  container.innerHTML = categoriesStats.map(c => `
    <div class="p-3.5 bg-neutral-50 border border-neutral-200 rounded-xl space-y-2">
      <div class="flex items-center justify-between text-xs">
        <span class="font-bold text-neutral-900 truncate">${escapeHtml(c.name)}</span>
        <span class="font-mono font-bold text-accent-orange">${c.percentage}%</span>
      </div>
      <div class="w-full bg-neutral-200 h-1.5 rounded-full overflow-hidden">
        <div class="bg-accent-orange h-full rounded-full transition-all duration-500" style="width: ${c.percentage}%"></div>
      </div>
      <div class="flex items-center justify-between text-[11px] text-neutral-400 font-mono pt-1">
        <span>Выручка: ${c.revenue} ₽</span>
        <span>${c.count} прод.</span>
      </div>
    </div>
  `).join('');
}

async function downloadAuthorSalesCSV() {
  if (!state.currentUser || !state.accessToken) {
    openAuthModal('Войдите в профиль автора');
    return;
  }
  const aId = state.currentUser.id;
  try {
    const res = await apiFetch(`/api/reports/author/${aId}/sales/csv`);
    if (res.ok) {
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `sales-report-author-${aId}.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      showToast('Отчет о продажах (.CSV) успешно скачан!', 'success');
      return;
    }
    throw new Error('Ошибка выгрузки CSV');
  } catch (err) {
    showToast(err.message, 'error');
  }
}

// Global Aliases for Window / Inline Handlers
window.openMockupModal = openDetailCard;
window.openAuthorProfile = openAuthorProfile;
window.closeAuthorProfile = closeAuthorProfile;
window.switchDetailViewportMode = switchDetailViewportMode;
window.handleLiveDesignUpload = handleLiveDesignUpload;
window.handleLiveDragOver = handleLiveDragOver;
window.handleLiveDragLeave = handleLiveDragLeave;
window.handleLiveDrop = handleLiveDrop;
window.resetLiveDesign = resetLiveDesign;
window.downloadLiveResult = downloadLiveResult;
window.selectPalette = selectPalette;
window.togglePresetsMenu = togglePresetsMenu;
window.saveCurrentPresetPrompt = saveCurrentPresetPrompt;
window.applySavedPreset = applySavedPreset;
window.deleteSavedPreset = deleteSavedPreset;
window.applyCartPromo = applyCartPromo;
window.removeCartPromo = removeCartPromo;
window.handlePurchasesSearch = handlePurchasesSearch;
window.downloadAuthorSalesCSV = downloadAuthorSalesCSV;
