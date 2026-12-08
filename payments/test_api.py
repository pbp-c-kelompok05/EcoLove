
from unittest.mock import Mock, patch

from django.contrib.auth.models import User
from django.test import override_settings
from django.urls import reverse

from rest_framework.test import APITestCase
from rest_framework.authtoken.models import Token

from items.models import Item
from payments.models import Order


@override_settings(
    MIDTRANS_SERVER_KEY='test-server-key',
    MIDTRANS_SNAP_URL='https://example.test/snap',
    MIDTRANS_STATUS_URL='https://example.test/status/{order_id}',
)
class PaymentAPITests(APITestCase):

    def setUp(self):
        self.buyer = User.objects.create_user(
            username='buyer',
            password='Test1234'
        )

        self.seller = User.objects.create_user(
            username='seller',
            password='Test1234'
        )

        self.token = Token.objects.create(user=self.buyer)

        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.token.key}'
        )

        self.item = Item.objects.create(
            user=self.seller,
            name='Eco Bag',
            price=75000,
            description='Reusable bag',
            category='OTHERS',
        )

    # 1. Authentication is required
    def test_authentication_required(self):
        self.client.credentials()

        response = self.client.get(
            reverse('payments_api:my-purchases')
        )

        self.assertEqual(response.status_code, 401)

    # 2. My Purchases only displays paid orders
    def test_my_purchases(self):
        paid_order = Order.objects.create(
            item=self.item,
            buyer=self.buyer,
            amount=75000,
            status='PAID',
        )

        Order.objects.create(
            item=self.item,
            buyer=self.buyer,
            amount=75000,
            status='PENDING',
        )

        response = self.client.get(
            reverse('payments_api:my-purchases')
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(
            response.data[0]['id'],
            str(paid_order.id)
        )

    # 3. Users cannot see another user's purchases
    def test_purchase_privacy(self):
        Order.objects.create(
            item=self.item,
            buyer=self.seller,
            amount=75000,
            status='PAID',
        )

        response = self.client.get(
            reverse('payments_api:my-purchases')
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 0)

    # 4. Check an existing pending order
    def test_pending_order(self):
        order = Order.objects.create(
            item=self.item,
            buyer=self.buyer,
            amount=75000,
            status='PENDING',
            snap_token='test-token',
        )

        response = self.client.get(
            reverse(
                'payments_api:pending-order',
                args=[self.item.id]
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['has_pending_order'])
        self.assertEqual(
            response.data['order_id'],
            str(order.id)
        )

    # 5. Create a Midtrans payment
    @patch('payments.api_views.requests.post')
    def test_create_payment(self, mock_post):
        mock_post.return_value = Mock(
            status_code=201,
            json=Mock(return_value={
                'token': 'test-snap-token',
                'redirect_url': 'https://example.test/payment',
            })
        )

        response = self.client.post(
            reverse(
                'payments_api:create-payment',
                args=[self.item.id]
            )
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            response.data['token'],
            'test-snap-token'
        )

        order = Order.objects.get(
            id=response.data['order_id']
        )

        self.assertEqual(order.buyer, self.buyer)
        self.assertEqual(order.amount, 75000)
        self.assertEqual(order.status, 'PENDING')
        self.assertEqual(
            order.redirect_url,
            'https://example.test/payment'
        )

    # 6. Resume payment without creating another order
    @patch('payments.api_views.requests.post')
    def test_resume_payment(self, mock_post):
        order = Order.objects.create(
            item=self.item,
            buyer=self.buyer,
            amount=75000,
            status='PENDING',
            snap_token='existing-token',
            redirect_url='https://example.test/payment',
        )

        response = self.client.post(
            reverse(
                'payments_api:create-payment',
                args=[self.item.id]
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['resumed'])
        self.assertEqual(
            response.data['order_id'],
            str(order.id)
        )
        self.assertEqual(
            response.data['redirect_url'],
            order.redirect_url
        )
        self.assertEqual(Order.objects.count(), 1)

        mock_post.assert_not_called()

    # 7. Prevent purchasing your own item
    def test_cannot_buy_own_item(self):
        self.item.user = self.buyer
        self.item.save()

        response = self.client.post(
            reverse(
                'payments_api:create-payment',
                args=[self.item.id]
            )
        )

        self.assertEqual(response.status_code, 403)

    # 8. Prevent purchasing a sold item
    def test_cannot_buy_sold_item(self):
        Order.objects.create(
            item=self.item,
            buyer=self.buyer,
            amount=75000,
            status='PAID',
        )

        response = self.client.post(
            reverse(
                'payments_api:create-payment',
                args=[self.item.id]
            )
        )

        self.assertEqual(response.status_code, 409)

    # 9. Synchronize successful payment status
    @patch('payments.api_views.requests.get')
    def test_sync_payment_status(self, mock_get):
        order = Order.objects.create(
            item=self.item,
            buyer=self.buyer,
            amount=75000,
            status='PENDING',
        )

        mock_get.return_value = Mock(
            status_code=200,
            json=Mock(return_value={
                'transaction_status': 'settlement',
            })
        )

        response = self.client.get(
            reverse(
                'payments_api:payment-status',
                args=[order.id]
            )
        )

        self.assertEqual(response.status_code, 200)

        order.refresh_from_db()

        self.assertEqual(order.status, 'PAID')
        self.assertTrue(self.item.is_sold)

    # 10. Users cannot access another user's order
    def test_order_privacy(self):
        order = Order.objects.create(
            item=self.item,
            buyer=self.seller,
            amount=75000,
            status='PENDING',
        )

        response = self.client.get(
            reverse(
                'payments_api:payment-status',
                args=[order.id]
            )
        )

        self.assertEqual(response.status_code, 404)
