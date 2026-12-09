
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Order
from .serializers import OrderSerializer
from items.models import Item

import requests
from django.conf import settings
from .views import _apply_status

# MY PURCHASES
@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def my_purchases_api(request):
    orders = Order.objects.filter(
        buyer=request.user,
        status='PAID'
    ).select_related(
        'item', 'item__user', 'buyer'
    ).order_by('-created_at')

    serializer = OrderSerializer(
        orders,
        many=True,
        context={'request': request}
    )

    return Response(
        serializer.data,
        status=status.HTTP_200_OK
    )


# PENDING ORDER
@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def pending_order_api(request, id):
    item = get_object_or_404(Item, id=id)

    order = Order.objects.filter(
        item=item,
        buyer=request.user,
        status='PENDING'
    ).exclude(
        snap_token=''
    ).order_by('-created_at').first()

    return Response({
        'has_pending_order': order is not None,
        'is_sold': item.is_sold,
        'is_owner': item.user_id == request.user.id,
        'order_id': str(order.id) if order else None,
    })



@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def create_payment_api(request, id):
    item = get_object_or_404(Item, id=id)

    # Prevent users from purchasing their own items
    if item.user_id == request.user.id:
        return Response({
            'message': 'You cannot buy your own item.'
        }, status=status.HTTP_403_FORBIDDEN)

    # Prevent purchasing an already sold item
    if item.is_sold:
        return Response({
            'message': 'This item has already been sold.'
        }, status=status.HTTP_409_CONFLICT)

    # Resume an existing pending payment
    existing = Order.objects.filter(
        item=item,
        buyer=request.user,
        status='PENDING'
    ).exclude(
        snap_token=''
    ).order_by('-created_at').first()

    if existing:
        return Response({
            'token': existing.snap_token,
            'redirect_url': existing.redirect_url or None,
            'order_id': str(existing.id),
            'amount': existing.amount,
            'status': existing.status,
            'resumed': True,
        }, status=status.HTTP_200_OK)

    # Create a new order
    order = Order.objects.create(
        item=item,
        buyer=request.user,
        amount=item.price
    )

    payload = {
        'transaction_details': {
            'order_id': str(order.id),
            'gross_amount': order.amount,
        },
        'item_details': [{
            'id': str(item.id),
            'price': order.amount,
            'quantity': 1,
            'name': item.name[:50],
        }],
        'customer_details': {
            'first_name': request.user.username,
        },
    }

    try:
        response = requests.post(
            settings.MIDTRANS_SNAP_URL,
            json=payload,
            auth=(settings.MIDTRANS_SERVER_KEY, ''),
            timeout=15,
        )

        if response.status_code not in (200, 201):
            order.status = 'FAILED'
            order.save(update_fields=['status'])

            return Response({
                'message': 'Failed to create payment.'
            }, status=status.HTTP_502_BAD_GATEWAY)

        data = response.json()
        token = data.get('token')

        if not token:
            return Response({
                'message': 'Invalid response from payment gateway.',
                'order_id': str(order.id),
            }, status=status.HTTP_502_BAD_GATEWAY)

        order.snap_token = token
        order.redirect_url = data.get('redirect_url') or ''

        order.save(update_fields=[
            'snap_token',
            'redirect_url',
        ])

        return Response({
            'token': order.snap_token,
            'redirect_url': order.redirect_url or None,
            'order_id': str(order.id),
            'amount': order.amount,
            'status': order.status,
            'resumed': False,
        }, status=status.HTTP_201_CREATED)

    except (requests.RequestException, ValueError):
        return Response({
            'message': 'Unable to confirm payment creation.',
            'order_id': str(order.id),
        }, status=status.HTTP_502_BAD_GATEWAY)


# SYNCHRONIZE PAYMENT STATUS
@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def sync_payment_status_api(request, id):
    order = get_object_or_404(
        Order,
        id=id,
        buyer=request.user
    )

    try:
        response = requests.get(
            settings.MIDTRANS_STATUS_URL.format(
                order_id=order.id
            ),
            auth=(settings.MIDTRANS_SERVER_KEY, ''),
            timeout=15,
        )

        if response.status_code == 200:
            _apply_status(order, response.json())
            order.refresh_from_db()

        elif response.status_code == 404:
            # Midtrans may not have a transaction yet
            # if the buyer has not selected a payment method.
            pass

        else:
            return Response({
                'message': 'Unable to verify payment status.',
                'status': order.status,
            }, status=status.HTTP_502_BAD_GATEWAY)

    except (requests.RequestException, ValueError):
        return Response({
            'message': 'Unable to verify payment status.',
            'status': order.status,
        }, status=status.HTTP_502_BAD_GATEWAY)

    serializer = OrderSerializer(
        order,
        context={'request': request}
    )

    return Response(
        serializer.data,
        status=status.HTTP_200_OK
    )



