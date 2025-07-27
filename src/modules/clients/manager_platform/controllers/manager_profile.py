import logging
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, Request, Response, HTTPException, logger

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

def manager_profile(manager_router: APIRouter, templates):
    @manager_router.get("/logout")
    async def logout(response: Response):
        redirect_response = RedirectResponse(url="/select-role", status_code=302)
        redirect_response.delete_cookie("manager_access_token")

        return redirect_response


    @manager_router.get("/manager/profile-data")
    async def get_manager_profile_data(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как менеджер пожалуйста"
            return RedirectResponse(url="/manager/login", status_code=303)
        manager_id = str(current_user["manager_id"])

        try:
            result = await db_conn.execute_query("""
                SELECT manager_name, full_name, manager_phone, manager_email, manager_city, manager_profile_cover_image, manager_profile_avatar_image
                FROM role.managers
                WHERE manager_id = $1
            """, (manager_id,))
            if result:
                return result[0]
            
            return {
                "manager_name": "",
                "full_name": "",
                "manager_phone": "",
                "manager_email": "",
                "manager_city": "",
                "cover_image": None,
                "avatar_image": None
            }
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")


    @manager_router.get("/manager/profile", response_class=HTMLResponse)
    async def get_manager_profile(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как менеджер пожалуйста"
            return RedirectResponse(url="/manager/login", status_code=303)

        return templates.TemplateResponse("manager-profile.html", {
            "request": request,
            "username": current_user.get('manager_name') or "Укажите ваше имя",
            "mxr": current_user.get('mxr') or "mxr.kz/",
            "fullname": current_user.get('full_name') or "Укажите ваше ФИО",
            "phone": current_user.get('manager_phone') or "Укажите ваш номер телефона",
            "email": current_user.get('manager_email') or "Укажите вашу почту",
            "city": current_user.get('manager_city') or "Укажите ваш город",
            "cover_image": current_user.get('manager_profile_cover_image'),
            "avatar_image": current_user.get('manager_profile_avatar_image')
        })