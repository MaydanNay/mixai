import os
import jwt
import logging
from jwt import PyJWTError
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Depends, Request, Response, HTTPException

from src.modules.auth.auth_mixai.utils.token_security import revoke_refresh_token
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

def user_profile(user_router: APIRouter, templates: Jinja2Templates):
    @user_router.get("/profile", response_class=HTMLResponse)
    async def get_user_profile(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)

        try:
            is_owner = bool(current_user.get("mxr"))
            return templates.TemplateResponse("user-profile.html", {
                "request": request,
                "is_manager": current_user.get("is_manager"),
                "is_business": current_user.get("is_business"),
                "username": current_user.get("user_name") if current_user.get("user_name") is not None else "Укажите ваше имя",
                "mxr": current_user.get("mxr") if current_user.get("mxr") is not None else "mxr.kz/",
                "phone": current_user.get("user_phone") if current_user.get("user_phone") is not None else "Укажите ваш номер телефона",
                "email": current_user.get("user_email") if current_user.get("user_email") is not None else "Укажите вашу почту",
                "city": current_user.get("user_city") if current_user.get("user_city") is not None else "Укажите ваш город",
                "cover_image": current_user.get("user_profile_cover_image") if current_user.get("user_profile_cover_image") is not None else "",
                "avatar_image": current_user.get("user_profile_avatar_image"),
                "is_owner": is_owner
            })
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")


    @user_router.get("/profile-data")
    async def get_business_profile_data(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)

        return {
            "username": current_user.get("user_name") or "",
            "mxr": current_user.get("mxr") or "",
            "phone": current_user.get("user_phone") or "",
            "email": current_user.get("user_email") or "",
            "city": current_user.get("user_city") or "",
            "cover_image": current_user.get("user_profile_cover_image") or "",
            "avatar_image": current_user.get("user_profile_avatar_image") or ""
        }
    
    @user_router.get("/logout")
    async def logout(response: Response, current_refresh_token: str = Cookie(None)):
        if current_refresh_token:
            try:
                payload = jwt.decode(current_refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
                jti = payload.get("jti")
                if jti:
                    await revoke_refresh_token(jti)
            except PyJWTError:
                pass
            
        redirect_response = RedirectResponse(url="/login", status_code=302)
        redirect_response.delete_cookie("access_token")
        redirect_response.delete_cookie("refresh_token")

        return redirect_response
