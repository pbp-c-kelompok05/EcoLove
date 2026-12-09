from rest_framework import serializers
from .models import Item

class ItemSerializer(serializers.ModelSerializer):
    seller = serializers.ReadOnlyField(source='user.username')
    like_count = serializers.SerializerMethodField()
    dislike_count = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()
    is_disliked = serializers.SerializerMethodField()
    is_owner = serializers.SerializerMethodField()

    class Meta:
        model = Item
        fields = [
            'id', 'name', 'price', 'description', 'category', 'image', 'seller',
            'like_count', 'dislike_count', 'is_liked', 'is_disliked', 'is_owner',
        ]

    def get_like_count(self, obj):
        return obj.liked_by.count()

    def get_dislike_count(self, obj):
        return obj.disliked_by.count()

    def get_is_liked(self, obj):
        request = self.context.get('request')
        if request is None or not request.user.is_authenticated:
            return False
        return obj.liked_by.filter(pk=request.user.pk).exists()

    def get_is_disliked(self, obj):
        request = self.context.get('request')
        if request is None or not request.user.is_authenticated:
            return False
        return obj.disliked_by.filter(pk=request.user.pk).exists()

    def get_is_owner(self, obj):
        request = self.context.get('request')
        if request is None or not request.user.is_authenticated:
            return False
        return obj.user_id == request.user.pk