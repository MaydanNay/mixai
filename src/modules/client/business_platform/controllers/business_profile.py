import os
import logging
from jose import jwt, JWTError
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Depends, Request, Response, HTTPException

from src.modules.auth.auth_mixai.utils.token_security import revoke_refresh_token
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

# Настройка конфигурации
ALGORITHM = os.getenv("ALGORITHM")
SECRET_KEY = os.getenv("SECRET_KEY")

def business_profile(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business-profile", response_class=HTMLResponse)
    async def business_profile(request: Request, current_user: dict = Depends(get_current_user_optional)):
        try:
            if current_user:
                return templates.TemplateResponse("business-profile.html", {
                    "request": request,
                    "username": current_user.get("business_name") if current_user.get("business_name") is not None else "Укажите название вашего бизнеса",
                    "mxr": current_user.get("mxr") if current_user.get("mxr") is not None else "mxr.kz/",
                    "fullname": current_user.get("business_owner_name") if current_user.get("business_owner_name") is not None else "Укажите ваше ФИО",
                    "phone": current_user.get("business_phone") if current_user.get("business_phone") is not None else "Укажите ваш номер телефона",
                    "email": current_user.get("business_email") if current_user.get("business_email") is not None else "Укажите вашу почту",
                    "city": current_user.get("business_city") if current_user.get("business_city") is not None else "Укажите ваш город",
                    "cover_image": current_user.get("business_profile_cover_image") if current_user.get("business_profile_cover_image") is not None else "",
                    "avatar_image": current_user.get("business_profile_avatar_image")
                })
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")


    @business_router.get("/business-profile-data")
    async def get_business_profile_data(request: Request, current_user: dict = Depends(get_current_user_optional)):
        return {
            "username": current_user.get("business_name") or "",
            "mxr": current_user.get("mxr") or "",
            "fullname": current_user.get("business_owner_name") or "",
            "phone": current_user.get("business_phone") or "",
            "email": current_user.get("business_email") or "",
            "city": current_user.get("business_city") or "",
            "cover_image": current_user.get("business_profile_cover_image") or "",
            "avatar_image": current_user.get("business_profile_avatar_image") or ""
        }

    # @business_router.get("/logout")
    # async def logout(response: Response):
    #     redirect_response = RedirectResponse(url="/select-role", status_code=302)
    #     redirect_response.delete_cookie("access_token")
    #     redirect_response.delete_cookie("refresh_token")
    #     return redirect_response
    
    @business_router.get("/logout")
    async def logout(response: Response, current_refresh_token: str = Cookie(None)):
        if current_refresh_token:
            try:
                # Извлекаем jti из refresh_token
                payload = jwt.decode(current_refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
                jti = payload.get("jti")
                if jti:
                    await revoke_refresh_token(jti)
            except JWTError:
                pass
        redirect_response = RedirectResponse(url="/select-role", status_code=302)
        redirect_response.delete_cookie("access_token")
        redirect_response.delete_cookie("refresh_token")
        return redirect_response
