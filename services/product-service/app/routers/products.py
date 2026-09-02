import json
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import Optional
import httpx
from app.dependencies import get_db, require_admin_token
from app.models import Product, Category
from app.schemas import ProductCreate, ProductUpdate, ProductResponse, ProductListResponse, MessageResponse
from app.config import settings
from shared.redis_client import cache_delete, cache_get, cache_set

router = APIRouter(prefix="/products", tags=["Products"])


def _product_dict(product, category_name=None):
    return {
        "id": str(product.id),
        "sku": product.sku,
        "name": product.name,
        "description": product.description,
        "price": float(product.price),
        "category_id": str(product.category_id) if product.category_id else None,
        "image_url": product.image_url,
        "is_active": product.is_active,
        "created_at": product.created_at,
        "updated_at": product.updated_at,
        "category_name": category_name,
    }


async def _invalidate_product_cache(request: Request, product_id: str | None = None):
    redis = getattr(request.app.state, "redis", None)
    if product_id:
        await cache_delete(redis, f"product:{product_id}")


async def _sync_inventory(product_id: str, authorization: str | None):
    if not authorization:
        return
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.put(
                f"{settings.INVENTORY_SERVICE_URL}/inventory/{product_id}",
                json={"available_quantity": 50},
                headers={"Authorization": authorization},
            )
    except Exception:
        pass

@router.get("", response_model=ProductListResponse)
async def list_products(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    q: Optional[str] = None,
    category_id: Optional[str] = None,
    is_active: Optional[bool] = None,
    db: AsyncSession = Depends(get_db)
):
    query = select(Product)
    
    if q:
        query = query.where(Product.name.ilike(f"%{q}%"))
    if category_id:
        query = query.where(Product.category_id == category_id)
    if is_active is not None:
        query = query.where(Product.is_active == is_active)
        
    total_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(total_query)
    total = total_result.scalar_one()
    
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    products = result.scalars().all()
    
    products_with_category_name = []
    for product in products:
        p_dict = {
            "id": str(product.id),
            "sku": product.sku,
            "name": product.name,
            "description": product.description,
            "price": float(product.price),
            "category_id": str(product.category_id) if product.category_id else None,
            "image_url": product.image_url,
            "is_active": product.is_active,
            "created_at": product.created_at,
            "updated_at": product.updated_at
        }
        if product.category_id:
            cat_query = select(Category).where(Category.id == product.category_id)
            cat_result = await db.execute(cat_query)
            cat = cat_result.scalar_one_or_none()
            if cat:
                p_dict["category_name"] = cat.name
        products_with_category_name.append(p_dict)
        
    return {
        "products": products_with_category_name,
        "total": total,
        "page": page,
        "page_size": page_size
    }

@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(product_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    redis = getattr(request.app.state, "redis", None)
    cached = await cache_get(redis, f"product:{product_id}")
    if cached:
        return json.loads(cached)
    query = select(Product).where(Product.id == product_id)
    result = await db.execute(query)
    product = result.scalar_one_or_none()
    
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
        
    p_dict = {
        "id": str(product.id),
        "sku": product.sku,
        "name": product.name,
        "description": product.description,
        "price": float(product.price),
        "category_id": str(product.category_id) if product.category_id else None,
        "image_url": product.image_url,
        "is_active": product.is_active,
        "created_at": product.created_at,
        "updated_at": product.updated_at
    }
    
    if product.category_id:
        cat_query = select(Category).where(Category.id == product.category_id)
        cat_result = await db.execute(cat_query)
        cat = cat_result.scalar_one_or_none()
        if cat:
            p_dict["category_name"] = cat.name
    await cache_set(redis, f"product:{product_id}", json.dumps(p_dict, default=str), 60)
    return p_dict

@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    product_in: ProductCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(require_admin_token)
):
    query = select(Product).where(Product.sku == product_in.sku)
    result = await db.execute(query)
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="SKU already exists")
        
    product = Product(
        sku=product_in.sku,
        name=product_in.name,
        description=product_in.description,
        price=product_in.price,
        category_id=product_in.category_id,
        image_url=product_in.image_url
    )
    db.add(product)
    await db.commit()
    await db.refresh(product)
    
    p_dict = {
        "id": str(product.id),
        "sku": product.sku,
        "name": product.name,
        "description": product.description,
        "price": float(product.price),
        "category_id": str(product.category_id) if product.category_id else None,
        "image_url": product.image_url,
        "is_active": product.is_active,
        "created_at": product.created_at,
        "updated_at": product.updated_at
    }
    await _sync_inventory(str(product.id), request.headers.get("Authorization"))
    return p_dict

@router.put("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: str,
    product_in: ProductUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(require_admin_token)
):
    query = select(Product).where(Product.id == product_id)
    result = await db.execute(query)
    product = result.scalar_one_or_none()
    
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
        
    update_data = product_in.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(product, key, value)
        
    await db.commit()
    await db.refresh(product)
    
    p_dict = {
        "id": str(product.id),
        "sku": product.sku,
        "name": product.name,
        "description": product.description,
        "price": float(product.price),
        "category_id": str(product.category_id) if product.category_id else None,
        "image_url": product.image_url,
        "is_active": product.is_active,
        "created_at": product.created_at,
        "updated_at": product.updated_at
    }
    await _invalidate_product_cache(request, product_id)
    return p_dict

@router.delete("/{product_id}", response_model=MessageResponse)
async def delete_product(
    product_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(require_admin_token)
):
    query = select(Product).where(Product.id == product_id)
    result = await db.execute(query)
    product = result.scalar_one_or_none()
    
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
        
    product.is_active = False
    await db.commit()
    await _invalidate_product_cache(request, product_id)
    return {"message": "Product deleted successfully"}
