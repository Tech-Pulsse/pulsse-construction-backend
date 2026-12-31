from rest_framework import serializers


class LocationSerializer(serializers.Serializer):
    latitude = serializers.DecimalField(max_digits=None, decimal_places=None, min_value=-90, max_value=90)
    longitude = serializers.DecimalField(max_digits=None, decimal_places=None, min_value=-180, max_value=180)


class TimeZoneSerializer(serializers.Serializer):
    time_zone = serializers.CharField(help_text='IANA name, e.g. Asia/Riyadh')
    utc_offset = serializers.CharField(help_text='e.g. +03:00')
    local_time = serializers.CharField(help_text='The time there now, e.g. 2026-12-29T14:59:00+03:00')
