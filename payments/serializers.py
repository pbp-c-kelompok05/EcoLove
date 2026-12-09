
from rest_framework import serializers

from .models import Order
from items.serializers import ItemSerializer


class OrderSerializer(serializers.ModelSerializer):
    item = ItemSerializer(read_only=True)
    buyer = serializers.ReadOnlyField(source='buyer.username')
    status_display = serializers.CharField(
        source='get_status_display',
        read_only=True
    )

    class Meta:
        model = Order
        fields = [
            'id',
            'item',
            'buyer',
            'amount',
            'status',
            'status_display',
            'created_at',
            'shipping_address',
            'note',
        ]
        read_only_fields = fields
