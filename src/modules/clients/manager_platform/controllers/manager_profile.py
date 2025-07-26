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
        manager_id = str(current_user["manager_id"])

        try:
            result = await db_conn.execute_query("""
                SELECT manager_name, full_name, manager_phone, manager_email, manager_city, cover_image, avatar_image
                FROM role.managers
                WHERE manager_id = $1
            """, (manager_id,))
            if result:
                profile = result[0]

                return templates.TemplateResponse("manager-profile.html", {
                    "request": request,
                    "username": profile['manager_name'] if profile['manager_name'] is not None else "Укажите ваше имя",
                    "mxr": profile['mxr'] if profile['mxr'] is not None else "mxr.kz/",
                    "fullname": profile['full_name'] if profile['full_name'] is not None else "Укажите ваше ФИО",
                    "phone": profile['manager_phone'] if profile['manager_phone'] is not None else "Укажите ваш номер телефона",
                    "email": profile['manager_email'] if profile['manager_email'] is not None else "Укажите вашу почту",
                    "city": profile['manager_city'] if profile['manager_city'] is not None else "Укажите ваш город",
                    "cover_image": profile['cover_image'] if profile['cover_image'] is not None else "cover_image",
                    "avatar_image": profile['avatar_image']
                })
        except Exception as e:
            logging.error(f"Ошибка базы данных: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")