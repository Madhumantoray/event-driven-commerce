from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List
from app.dependencies import get_db, require_admin_token
from app.models import Category
from app.schemas import CategoryCreate, CategoryResponse, CategoryListResponse

router = APIRouter(prefix="/categories", tags=["Categories"])

@router.get("", response_model=CategoryListResponse)
async def list_categories(db: AsyncSession = Depends(get_db)):
    query = select(Category)
    result = await db.execute(query)
    categories = result.scalars().all()
    
    total_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(total_query)
    total = total_result.scalar_one()
    
    return {
        "categories": [
            {
                "id": str(c.id),
                "name": c.name,
                "description": c.description,
                "created_at": c.created_at
            } for c in categories
        ],
        "total": total
    }

@router.post("", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
async def create_category(
    category_in: CategoryCreate,
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(require_admin_token)
):
    query = select(Category).where(Category.name == category_in.name)
    result = await db.execute(query)
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Category with this name already exists")
        
    category = Category(
        name=category_in.name,
        description=category_in.description
    )
    db.add(category)
    await db.commit()
    await db.refresh(category)
    
    return {
        "id": str(category.id),
        "name": category.name,
        "description": category.description,
        "created_at": category.created_at
    }
