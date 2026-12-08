from apps.common.models import SoftDeleteManager, SoftDeleteQuerySet


class DocumentQuerySet(SoftDeleteQuerySet):
    def with_access(self, user):
        from .access import access_rank_expr

        return self.annotate(my_access_rank=access_rank_expr(user))

    def visible_to(self, user):
        """Единственная точка видимости документов (ARCHITECTURE §7.4). Одна SQL-выборка."""
        return self.filter(is_deleted=False).with_access(user).filter(my_access_rank__gt=0)


class DocumentManager(SoftDeleteManager.from_queryset(DocumentQuerySet)):
    pass
