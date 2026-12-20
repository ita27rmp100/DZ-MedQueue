# pour la creation du JWT secret
python -c "import secrets; print(secrets.token_urlsafe(48))"