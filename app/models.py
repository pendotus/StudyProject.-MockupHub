from pydantic import BaseModel, Field
from typing import Optional, List

class UserRegister(BaseModel):
    email: str
    password: str = Field(min_length=4)
    name: str

class UserLogin(BaseModel):
    email: str
    password: str

class UserOut(BaseModel):
    id: int
    email: str
    name: str
    role: str
    balance: float
    avatar_url: Optional[str] = None
    social_telegram: Optional[str] = None
    social_behance: Optional[str] = None
    social_dribbble: Optional[str] = None
    banner_url: Optional[str] = None
    bio: Optional[str] = None
    featured_mockup_ids: Optional[str] = None

class UserProfileUpdate(BaseModel):
    name: Optional[str] = None
    avatar_url: Optional[str] = None
    social_telegram: Optional[str] = None
    social_behance: Optional[str] = None
    social_dribbble: Optional[str] = None
    banner_url: Optional[str] = None
    bio: Optional[str] = None
    featured_mockup_ids: Optional[str] = None

class CategoryOut(BaseModel):
    id: int
    name: str
    slug: str
    parent_id: Optional[int] = None
    level: int

class MockupGalleryItem(BaseModel):
    id: int
    mockup_id: int
    image_url: str
    display_order: int = 0

class MockupOut(BaseModel):
    id: int
    title: str
    slug: str
    description: str
    category_id: int
    category_name: str
    subcategory_name: str
    material_name: str
    format: str
    file_size_mb: float
    resolution: str
    layers_type: str
    license: str
    is_free: bool
    price: float
    preview_url: str
    author_id: int
    author_name: str
    downloads_count: int
    sales_count: int
    style: Optional[str] = "minimal"
    angle: Optional[str] = "front"
    color_palette: Optional[str] = "dark"
    screen_rect: Optional[str] = None
    status: str
    created_at: str
    gallery: Optional[List[str]] = None
    average_rating: Optional[float] = 0.0
    reviews_count: Optional[int] = 0

class PurchaseRequest(BaseModel):
    mockup_id: int
    user_id: Optional[int] = 1

class PayoutRequest(BaseModel):
    author_id: Optional[int] = None
    amount: float = Field(gt=0)
    payment_details: str

# Sprint 2 Models
class CartItemAdd(BaseModel):
    user_id: Optional[int] = 1
    mockup_id: int

class CartCheckout(BaseModel):
    user_id: Optional[int] = 1
    payment_method: str = "balance"
    card_last4: str = "4242"
    promo_code: Optional[str] = None

class ReviewCreate(BaseModel):
    mockup_id: int
    user_id: Optional[int] = 1
    rating: int = Field(ge=1, le=5)
    comment: str

class AuthorReplyCreate(BaseModel):
    author_id: Optional[int] = None
    reply: str

class PurchaseCreate(BaseModel):
    user_id: int = 1
    mockup_id: int
    price_paid: Optional[float] = 0.0
    payment_method: Optional[str] = "balance"

class BatchPayoutApproveRequest(BaseModel):
    payout_ids: List[int]

class BatchMockupStatusRequest(BaseModel):
    mockup_ids: List[int]
    status: str = "active"

# Version 3.0 Models
class PromocodeValidateRequest(BaseModel):
    code: str
    user_id: int = 1
    cart_total: float = Field(ge=0.0)

class PromocodeCreateRequest(BaseModel):
    code: str
    discount_type: str = "percent"
    discount_value: float = Field(gt=0.0)
    max_uses: int = 1000

class SearchPresetCreateRequest(BaseModel):
    user_id: int = 1
    name: str
    query_params: str
