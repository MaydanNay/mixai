import logging
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, HTTPException, Request, Response

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

def manager_profile(manager_router: APIRouter, templates):
    @manager_router.get("/manager/profile", response_class=HTMLResponse)
    async def get_manager_profile(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как менеджер пожалуйста"
            return RedirectResponse(url="/manager/login", status_code=303)
        
        try:
            is_owner = bool(current_user.get("mxr"))
            return templates.TemplateResponse("manager-profile.html", {
                "request": request,
                "username": current_user.get('manager_name') or "Укажите ваше имя",
                "mxr": current_user.get('mxr') or "mxr.kz/",
                "fullname": current_user.get('full_name') or "Укажите ваше ФИО",
                "phone": current_user.get('manager_phone') or "Укажите ваш номер телефона",
                "email": current_user.get('manager_email') or "Укажите вашу почту",
                "city": current_user.get('manager_city') or "Укажите ваш город",
                "cover_image": current_user.get('manager_profile_cover_image'),
                "avatar_image": current_user.get('manager_profile_avatar_image'),
                "is_owner": is_owner
            })
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")

    @manager_router.get("/manager/profile-data")
    async def get_manager_profile_data(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как менеджер пожалуйста"
            return RedirectResponse(url="/manager/login", status_code=303)

        return {
            "username": current_user.get("manager_name") or "",
            "mxr": current_user.get("full_name") or "",
            "phone": current_user.get("manager_phone") or "",
            "email": current_user.get("manager_email") or "",
            "city": current_user.get("manager_city") or "",
            "cover_image": current_user.get("manager_profile_cover_image") or "",
            "avatar_image": current_user.get("manager_profile_avatar_image") or ""
        }



    @manager_router.get("/logout")
    async def logout(response: Response):
        redirect_response = RedirectResponse(url="/select-role", status_code=302)
        redirect_response.delete_cookie("manager_access_token")

        return redirect_response