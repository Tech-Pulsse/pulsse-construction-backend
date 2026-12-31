from django.utils import dateparse


def parse_datetime(value):
    try:
        return dateparse.parse_datetime(value)
    except ValueError:
        return None


def parse_date(value):
    try:
        return dateparse.parse_date(value)
    except ValueError:
        return None
