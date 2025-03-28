.
├── ARCHITECTURE.md
├── README.md
├── docker
│   ├── Dockerfile
│   └── docker-compose.yml
├── image_urls.json
├── requirements.txt
├── src
│   ├── config
│   │   └── logging_config.py
│   ├── database
│   │   ├── db_connection.py
│   │   ├── db_queries_bot.py
│   │   └── tables
│   │       ├── tables_bots.py
│   │       ├── tables_chats.py
│   │       ├── tables_managers_and_business.py
│   │       └── tables_pasiflora.py
│   ├── modules
│   │   ├── auth
│   │   │   ├── controllers
│   │   │   │   ├── forgot_password.py
│   │   │   │   ├── login.py
│   │   │   │   ├── new_password.py
│   │   │   │   └── register.py
│   │   │   ├── css
│   │   │   │   └── auth.css
│   │   │   ├── html
│   │   │   │   ├── forgot-password-success.html
│   │   │   │   ├── forgot-password.html
│   │   │   │   ├── new-password.html
│   │   │   │   └── password-changed.html
│   │   │   └── utils
│   │   │       ├── auth_validators.py
│   │   │       ├── token_security.py
│   │   │       └── token_serializer.py
│   │   ├── bot
│   │   │   ├── AI_CRM_Specialist
│   │   │   │   ├── AI_CRM_Specialist.py
│   │   │   │   └── crm
│   │   │   │       ├── pasiflora
│   │   │   │       │   ├── APIs
│   │   │   │       │   │   ├── GET
│   │   │   │       │   │   │   ├── bouquets_composition.py
│   │   │   │       │   │   │   ├── bouquets_showcase.py
│   │   │   │       │   │   │   ├── bouquets_specifications.py
│   │   │   │       │   │   │   ├── categories.py
│   │   │   │       │   │   │   ├── customers.py
│   │   │   │       │   │   │   ├── items_catalog.py
│   │   │   │       │   │   │   └── orders.py
│   │   │   │       │   │   ├── POST
│   │   │   │       │   │   │   ├── create_customer.py
│   │   │   │       │   │   │   └── create_new_order.py
│   │   │   │       │   │   ├── pasiflora_connection.py
│   │   │   │       │   │   ├── pasiflora_synchronizer.py
│   │   │   │       │   │   └── pasiflora_token.py
│   │   │   │       │   ├── database
│   │   │   │       │   │   ├── db.py
│   │   │   │       │   │   └── db_cache.py
│   │   │   │       │   ├── pasiflora.py
│   │   │   │       │   ├── services
│   │   │   │       │   │   └── check_or_create_customer.py
│   │   │   │       │   ├── utils
│   │   │   │       │   │   ├── parse_date.py
│   │   │   │       │   │   └── process_image.py
│   │   │   │       │   └── wip
│   │   │   │       │       ├── sourse
│   │   │   │       │       │   ├── create_sourse.py
│   │   │   │       │       │   └── sourse.py
│   │   │   │       │       ├── test.py
│   │   │   │       │       ├── update_customer.py
│   │   │   │       │       └── workers
│   │   │   │       │           └── list_workers.py
│   │   │   │       └── poster
│   │   │   ├── AI_Consultant
│   │   │   │   ├── AI_consultant.py
│   │   │   │   ├── instructions.py
│   │   │   │   ├── process_order.py
│   │   │   │   ├── run_instruction.py
│   │   │   │   └── tools.py
│   │   │   ├── AI_Manager
│   │   │   │   ├── AI_Manager.py
│   │   │   │   ├── auth_telegram.py
│   │   │   │   ├── notification_telegram.py
│   │   │   │   └── telegram_bot.py
│   │   │   ├── AI_Salesperson
│   │   │   ├── poll_new_bots.py
│   │   │   ├── services
│   │   │   │   ├── assistant_response_handler.py
│   │   │   │   ├── bot_data_service.py
│   │   │   │   ├── openai_synchronizer.py
│   │   │   │   └── user_message_handler.py
│   │   │   └── utils
│   │   │       ├── download_images_crm.py
│   │   │       ├── image_processing.py
│   │   │       ├── phone_verification.py
│   │   │       └── process_user_image.py
│   │   ├── client
│   │   │   ├── admin_platform
│   │   │   │   ├── controllers
│   │   │   │   │   └── create_bot.py
│   │   │   │   ├── css
│   │   │   │   │   └── style_bot.css
│   │   │   │   └── html
│   │   │   │       ├── bot.html
│   │   │   │       ├── bot_create.html
│   │   │   │       └── bot_edit.html
│   │   │   ├── business_platform
│   │   │   │   ├── controllers
│   │   │   │   │   └── business_dashboard.py
│   │   │   │   ├── css
│   │   │   │   │   ├── ai_staff_section.css
│   │   │   │   │   ├── basic_client.css
│   │   │   │   │   └── header.css
│   │   │   │   └── html
│   │   │   │       ├── business-dashboard.html
│   │   │   │       ├── login-business.html
│   │   │   │       └── register-business.html
│   │   │   └── manager_platform
│   │   │       ├── controllers
│   │   │       │   └── manager_dashboard.py
│   │   │       ├── css
│   │   │       │   ├── add_client_section.css
│   │   │       │   ├── basic.css
│   │   │       │   ├── cabinet.css
│   │   │       │   ├── education_section.css
│   │   │       │   ├── header.css
│   │   │       │   ├── manager-dashboard
│   │   │       │   │   ├── add_client_section.css
│   │   │       │   │   ├── basic.css
│   │   │       │   │   ├── education_section.css
│   │   │       │   │   ├── header.css
│   │   │       │   │   └── profit_section.css
│   │   │       │   └── profit_section.css
│   │   │       └── html
│   │   │           ├── create-business.html
│   │   │           ├── login-manager.html
│   │   │           ├── manager-dashboard.html
│   │   │           └── register-manager.html
│   │   ├── common
│   │   │   ├── private
│   │   │   │   ├── images.py
│   │   │   │   └── webhook.py
│   │   │   ├── public
│   │   │   │   ├── css
│   │   │   │   │   └── base.css
│   │   │   │   ├── favicons
│   │   │   │   │   └── favicon.ico
│   │   │   │   ├── images
│   │   │   │   │   ├── add.svg
│   │   │   │   │   ├── add_client.svg
│   │   │   │   │   ├── arrow.svg
│   │   │   │   │   ├── background.png
│   │   │   │   │   ├── background.webp
│   │   │   │   │   ├── defult-avatar.svg
│   │   │   │   │   ├── logo.ico
│   │   │   │   │   ├── notification.svg
│   │   │   │   │   ├── off.ico
│   │   │   │   │   ├── on.ico
│   │   │   │   │   ├── right.svg
│   │   │   │   │   ├── select_1.svg
│   │   │   │   │   └── select_2.svg
│   │   │   │   └── js
│   │   │   │       ├── inputPhone.js
│   │   │   │       ├── togglePassword.js
│   │   │   │       └── webpCheck.js
│   │   │   ├── services
│   │   │   │   └── mailer.py
│   │   │   └── templates
│   │   │       ├── auth_base.html
│   │   │       ├── home.html
│   │   │       └── select-role.html
│   │   ├── sendpulse
│   │   │   ├── sendpulse_api.py
│   │   │   ├── sendpulse_token.py
│   │   │   └── services
│   │   │       ├── instagram_service.py
│   │   │       ├── live_chat_service.py
│   │   │       ├── telegram_service.py
│   │   │       └── whatsapp_service.py
│   │   └── web
│   │       ├── controllers
│   │       │   ├── home.py
│   │       │   └── select_role.py
│   │       ├── css
│   │       │   ├── home
│   │       │   └── select-role
│   │       │       ├── background_text.css
│   │       │       ├── continue_button.css
│   │       │       ├── roles_container.css
│   │       │       └── select_role_basic.css
│   │       └── html
│   │           ├── auth_base.html
│   │           ├── home.html
│   │           └── select-role.html
│   ├── routers
│   │   ├── admin_router.py
│   │   ├── auth_router.py
│   │   ├── business_router.py
│   │   ├── manager_router.py
│   │   ├── private_router.py
│   │   └── web_router.py
│   └── server
│       ├── app.py
│       ├── initializers
│       │   ├── init_db.py
│       │   ├── init_first_bot_id.py
│       │   └── init_routes.py
│       ├── middleware
│       └── startup.py
└── support.txt

66 directories, 146 files
