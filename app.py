
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from datetime import date
from typing import Optional
from datetime import datetime

from main import (
    mcp,
    add_expense,
    list_expenses,
    summarize,
    delete_expense,
    edit_expense
)

mcp_app = mcp.http_app(path="/")

app = FastAPI(lifespan=mcp_app.lifespan)


class ExpenseCreate(BaseModel):
    date: date
    amount: float = Field(gt=0)
    category: str = Field(min_length=1)
    subcategory: str = ""
    note: str = ""


class ExpenseUpdate(BaseModel):
    date: Optional[date] = None
    amount: Optional[float] = Field(default=None, gt=0)
    category: Optional[str] = Field(default=None, min_length=1)
    subcategory: Optional[str] = None
    note: Optional[str] = None


class ExpenseResponse(BaseModel):
    status: str
    message: Optional[str] = None
    id: Optional[int] = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/expenses", response_model=ExpenseResponse)
def create_expense(expense: ExpenseCreate):
    data = expense.model_dump()
    data["date"] = data["date"].isoformat()

    return add_expense(**data)


@app.get("/expenses")
def get_expenses(start_date: date, end_date: date):
    return list_expenses(
        start_date.isoformat(),
        end_date.isoformat()
    )


@app.get("/expenses/summary")
def get_summary(
    start_date: date,
    end_date: date,
    category: Optional[str] = None
):
    return summarize(
        start_date.isoformat(),
        end_date.isoformat(),
        category
    )


@app.put("/expenses/{expense_id}", response_model=ExpenseResponse)
def update_expense(expense_id: int, expense: ExpenseUpdate):
    data = expense.model_dump(exclude_unset=True)

    if not data:
        raise HTTPException(status_code=400, detail="No fields to update")

    if "date" in data and data["date"] is not None:
        data["date"] = data["date"].isoformat()

    result = edit_expense(expense_id, **data)

    if result["status"] == "error":
        raise HTTPException(status_code=404, detail=result["message"])

    return result


@app.delete("/expenses/{expense_id}", response_model=ExpenseResponse)
def remove_expense(expense_id: int):
    result = delete_expense(expense_id)

    if result["status"] == "error":
        raise HTTPException(status_code=404, detail=result["message"])

    return result


app.mount("/mcp", mcp_app)
