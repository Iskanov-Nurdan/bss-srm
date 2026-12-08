from django.core.paginator import Page
from django.core.paginator import Paginator as DjangoPaginator
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.utils.urls import remove_query_param, replace_query_param

from .exceptions import ApiError


class StandardPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100

    def _link(self, request, number):
        url = request.get_full_path()
        if number == 1:
            return remove_query_param(url, self.page_query_param)
        return replace_query_param(url, self.page_query_param, number)

    def paginate_queryset(self, queryset, request, view=None):
        self.request = request
        page_size = self.get_page_size(request)
        if not page_size:
            return None
        raw = request.query_params.get(self.page_query_param, "1")
        try:
            number = int(raw)
            if number < 1:
                raise ValueError
        except (TypeError, ValueError):
            raise ApiError(
                400,
                "validation_error",
                "Проверьте введённые данные",
                {"page": ["Некорректный номер страницы."]},
            )
        paginator = DjangoPaginator(queryset, page_size)
        self._paginator = paginator
        last = paginator.num_pages
        if number > last:
            self.page = Page([], number, paginator)
            self._oob = True
            return []
        self._oob = False
        self.page = paginator.page(number)
        return list(self.page)

    def get_next_link(self):
        if self._oob or not self.page.has_next():
            return None
        return self._link(self.request, self.page.number + 1)

    def get_previous_link(self):
        if self._oob:
            return self._link(self.request, self._paginator.num_pages)
        if not self.page.has_previous():
            return None
        return self._link(self.request, self.page.number - 1)

    def paginated_data(self, data, **extra):
        out = {
            "count": self._paginator.count,
            "next": self.get_next_link(),
            "previous": self.get_previous_link(),
        }
        out.update(extra)
        out["results"] = data
        return out

    def get_paginated_response(self, data):
        return Response(self.paginated_data(data))

    def get_paginated_response_schema(self, schema):
        return {
            "type": "object",
            "properties": {
                "count": {"type": "integer"},
                "next": {"type": "string", "nullable": True},
                "previous": {"type": "string", "nullable": True},
                "results": schema,
            },
        }
