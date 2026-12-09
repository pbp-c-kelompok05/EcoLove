from django.urls import path

from . import api_views

app_name = 'payments_api'

urlpatterns = [
    path(
        'my-purchases/',
        api_views.my_purchases_api,
        name='my-purchases'
    ),
    path(
        'pending/<uuid:id>/',
        api_views.pending_order_api,
        name='pending-order'
    ),
    path(
        'pay/<uuid:id>/',
        api_views.create_payment_api,
        name='create-payment'
    ),
    path(
        'status/<uuid:id>/',
        api_views.sync_payment_status_api,
        name='payment-status'
    ),
]