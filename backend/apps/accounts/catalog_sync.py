from .catalog import DEFAULT_MATRIX, PERMISSIONS, ROLES


def sync_catalog(Role, Permission):
    """Создаёт роли и разрешения, если их нет. Матрица по умолчанию назначается только для
    вновь созданного разрешения: уже настроенные связи не перезаписываются."""
    roles = {}
    for code, name, description, rank in ROLES:
        role, _ = Role.objects.get_or_create(
            code=code, defaults={"name": name, "description": description, "rank": rank}
        )
        roles[code] = role
    for codename, name, description in PERMISSIONS:
        perm, created = Permission.objects.get_or_create(
            codename=codename, defaults={"name": name, "description": description}
        )
        if created:
            for role_code in DEFAULT_MATRIX[codename]:
                roles[role_code].permissions.add(perm)
