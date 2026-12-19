from datetime import datetime, timezone
from rest_framework import serializers


class RoutePlanRequestSerializer(serializers.Serializer):
    origin = serializers.CharField(max_length=255)
    destination = serializers.CharField(max_length=255)
    origin_lat = serializers.FloatField(required=False)
    origin_lon = serializers.FloatField(required=False)
    destination_lat = serializers.FloatField(required=False)
    destination_lon = serializers.FloatField(required=False)
    departure_time = serializers.DateTimeField(required=False)
    load_weight_lbs = serializers.FloatField(min_value=0, max_value=200000, default=35000)
    interval_miles = serializers.ChoiceField(choices=[10, 25, 50], default=25)

    def validate_departure_time(self, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class HeatmapRequestSerializer(serializers.Serializer):
    min_lat = serializers.FloatField(min_value=-85.0, max_value=85.0)
    max_lat = serializers.FloatField(min_value=-85.0, max_value=85.0)
    min_lon = serializers.FloatField(min_value=-180.0, max_value=180.0)
    max_lon = serializers.FloatField(min_value=-180.0, max_value=180.0)
    departure_time = serializers.DateTimeField(required=False)
    load_weight_lbs = serializers.FloatField(min_value=0, max_value=200000, default=35000)
    hours = serializers.IntegerField(min_value=1, max_value=48, default=48)

    def validate_departure_time(self, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
