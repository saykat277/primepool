from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pathlib import Path

router = APIRouter(tags=["Pages"])

templates = Jinja2Templates(
    directory=str(Path(__file__).resolve().parent.parent / "templates")
)


@router.get("/", response_class=HTMLResponse)
def landing(request: Request):
    return templates.TemplateResponse("landing.html", {"request": request})


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse("register.html", {"request": request})


@router.get("/verify", response_class=HTMLResponse)
def verify_page(request: Request):
    return templates.TemplateResponse("verify.html", {"request": request})


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})


@router.get("/deposit", response_class=HTMLResponse)
def deposit_page(request: Request):
    return templates.TemplateResponse("deposit.html", {"request": request})


@router.get("/withdraw", response_class=HTMLResponse)
def withdraw_page(request: Request):
    return templates.TemplateResponse("withdraw.html", {"request": request})


@router.get("/invest", response_class=HTMLResponse)
def invest_page(request: Request):
    return templates.TemplateResponse("invest.html", {"request": request})


@router.get("/history", response_class=HTMLResponse)
def history_page(request: Request):
    return templates.TemplateResponse("history.html", {"request": request})


@router.get("/profile", response_class=HTMLResponse)
def profile_page(request: Request):
    return templates.TemplateResponse("profile.html", {"request": request})


# ============ ADMIN PAGES ============

@router.get("/admin", response_class=HTMLResponse)
def admin_overview_page(request: Request):
    return templates.TemplateResponse("admin/admin_overview.html", {"request": request})


@router.get("/admin/users", response_class=HTMLResponse)
def admin_users_page(request: Request):
    return templates.TemplateResponse("admin/admin_users.html", {"request": request})


@router.get("/admin/deposits", response_class=HTMLResponse)
def admin_deposits_page(request: Request):
    return templates.TemplateResponse("admin/admin_deposits.html", {"request": request})


@router.get("/admin/withdraws", response_class=HTMLResponse)
def admin_withdraws_page(request: Request):
    return templates.TemplateResponse("admin/admin_withdraws.html", {"request": request})


@router.get("/admin/pools", response_class=HTMLResponse)
def admin_pools_page(request: Request):
    return templates.TemplateResponse("admin/admin_pools.html", {"request": request})


@router.get("/admin/profit", response_class=HTMLResponse)
def admin_profit_page(request: Request):
    return templates.TemplateResponse("admin/admin_profit.html", {"request": request})


@router.get("/admin/wallets", response_class=HTMLResponse)
def admin_wallets_page(request: Request):
    return templates.TemplateResponse("admin/admin_wallets.html", {"request": request})