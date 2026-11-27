from typing import Any, Dict
from fastapi import APIRouter, Depends

from app.models import CartCheckout, CartItemAdd
from app.security import require_user
from app.services.cart_service import CartService

router = APIRouter(prefix="/api/cart", tags=["Cart"])


@router.get("")
@router.get("/")
def get_cart(current_user: Dict[str, Any] = Depends(require_user)):
    return CartService.get_cart(user_id=current_user["id"])


@router.post("/add")
def add_to_cart(
    item: CartItemAdd,
    current_user: Dict[str, Any] = Depends(require_user),
):
    return CartService.add_to_cart(user_id=current_user["id"], mockup_id=item.mockup_id)


@router.post("/remove")
def remove_from_cart_post(
    item: CartItemAdd,
    current_user: Dict[str, Any] = Depends(require_user),
):
    return CartService.remove_from_cart(user_id=current_user["id"], mockup_id=item.mockup_id)


@router.delete("/items/{mockup_id}")
def delete_cart_item(
    mockup_id: int,
    current_user: Dict[str, Any] = Depends(require_user),
):
    return CartService.remove_from_cart(user_id=current_user["id"], mockup_id=mockup_id)


@router.delete("/{mockup_id}")
def delete_cart_item_direct(
    mockup_id: int,
    current_user: Dict[str, Any] = Depends(require_user),
):
    return CartService.remove_from_cart(user_id=current_user["id"], mockup_id=mockup_id)


@router.delete("")
@router.delete("/")
def clear_cart(current_user: Dict[str, Any] = Depends(require_user)):
    return CartService.clear_cart(user_id=current_user["id"])


@router.post("/checkout")
def checkout(
    checkout_data: CartCheckout,
    current_user: Dict[str, Any] = Depends(require_user),
):
    return CartService.checkout(
        user_id=current_user["id"],
        payment_method=checkout_data.payment_method,
        card_last4=checkout_data.card_last4,
        promo_code=checkout_data.promo_code,
    )
