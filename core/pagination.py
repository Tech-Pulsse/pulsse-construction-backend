from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """Default for list endpoints: ?page=2&page_size=50 (at most 100 per page).

    A list that is always small (roles, permissions) turns it off with
    `pagination_class = None`.
    """

    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100
