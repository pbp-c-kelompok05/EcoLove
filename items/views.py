import hashlib, hmac, json, requests

from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import requires_csrf_token, csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from django.shortcuts import render, get_object_or_404, redirect
from django.db.models import Exists, OuterRef
from django.conf import settings

#REST IMPORTS
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework import status

#ITEMS JSON
from .serializers import ItemSerializer

from .models import Item
from .forms import ItemForm
from payments.models import Order


def _resolve_user(request):
    if request.user and request.user.is_authenticated:
        return request.user
    auth_header = request.headers.get('Authorization', '')
    if auth_header.startswith('Token '):
        key = auth_header[6:].strip()
        if key:
            token = Token.objects.select_related('user').filter(key=key).first()
            if token and token.user.is_active:
                return token.user
    return None

#marketplace umum (karen)
def show_marketplace(request):
    all_items = Item.objects.all().order_by('-id')
    return render(request, 'marketplace.html', {'items': all_items})

#marketplace pribadi milik user (karen)
@login_required(login_url='/login/')
def my_marketplace(request):
    user_items = Item.objects.filter(user=request.user).annotate(
        sold=Exists(Order.objects.filter(item=OuterRef('pk'), status='PAID')) #payment component
    ).order_by('-id')
    return render(request, 'my_marketplace.html', {'user_items': user_items})

# karen
def item_detail(request, id):
    item = get_object_or_404(Item, id=id)
    pending_order = None
    if request.user.is_authenticated:
        pending_order = Order.objects.filter(
            item=item, buyer=request.user, status='PENDING'
        ).first()
    return render(request, 'item_detail.html', {
        'item': item,
        'pending_order': pending_order,
        'midtrans_client_key': settings.MIDTRANS_CLIENT_KEY,
        'midtrans_snap_js': settings.MIDTRANS_SNAP_JS,
    })

@login_required(login_url='/login/')
def like_item(request, id):
    item = get_object_or_404(Item, id=id)
    
    if request.user in item.disliked_by.all():
        item.disliked_by.remove(request.user)
        
    if request.user in item.liked_by.all():
        item.liked_by.remove(request.user)
    else:
        item.liked_by.add(request.user)
        
    return redirect('items:show_marketplace')

@csrf_exempt
@require_POST
def like_item_ajax(request, id):
    user = _resolve_user(request)
    if not user:
        return JsonResponse(
            {"message": "Only logged-in users allowed to give likes."},
            status=403,
        )

    item = get_object_or_404(Item, id=id)

    if user == item.user:
        return JsonResponse(
            {"message": "Cannot give likes to owned items."},
            status=403,
        )
        
    if user in item.disliked_by.all():
        item.disliked_by.remove(user)
        
    liked_users = item.liked_by.all()
    is_liked = user in liked_users
    if is_liked:
        item.liked_by.remove(user)
        message = "Successfully removed like from item."
    else:
        item.liked_by.add(user)
        message = "Successfully gave like to item."

    liked_users = item.liked_by.all()
    is_liked = user in liked_users
    disliked_users = item.disliked_by.all()
    is_disliked = user in disliked_users

    return JsonResponse(
        {
            "message": message,
            "like_count": liked_users.count(),
            "is_liked": is_liked,
            "dislike_count": disliked_users.count(),
            "is_disliked": is_disliked,
        },
        status=201
    )

@login_required(login_url='/login/')
def dislike_item(request, id):
    item = get_object_or_404(Item, id=id)
    
    if request.user in item.liked_by.all():
        item.liked_by.remove(request.user)
        
    if request.user in item.disliked_by.all():
        item.disliked_by.remove(request.user)
    else:
        item.disliked_by.add(request.user)
        
    return redirect('items:show_marketplace')

@csrf_exempt
@require_POST
def dislike_item_ajax(request, id):
    user = _resolve_user(request)
    if not user:
        return JsonResponse(
            {"message": "Only logged-in users allowed to give dislikes."},
            status=403,
        )

    item = get_object_or_404(Item, id=id)

    if user == item.user:
        return JsonResponse(
            {"message": "Cannot give dislikes to owned items."},
            status=403,
        )
        
    if user in item.liked_by.all():
        item.liked_by.remove(user)
        
    disliked_users = item.disliked_by.all()
    is_disliked = user in disliked_users
    if is_disliked:
        item.disliked_by.remove(user)
        message = "Successfully removed dislike from item."
    else:
        item.disliked_by.add(user)
        message = "Successfully gave dislike to item."

    liked_users = item.liked_by.all()
    is_liked = user in liked_users
    disliked_users = item.disliked_by.all()
    is_disliked = user in disliked_users

    return JsonResponse(
        {
            "message": message,
            "like_count": liked_users.count(),
            "is_liked": is_liked,
            "dislike_count": disliked_users.count(),
            "is_disliked": is_disliked,
        },
        status=201
    )

#karen
@csrf_exempt
def add_item(request):
    is_flutter = (
        request.content_type == 'application/json'
        or request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        or request.headers.get('Authorization', '').startswith('Token ')
    )

    if request.method == 'POST':
        if is_flutter:
            user = _resolve_user(request)
            if not user:
                return JsonResponse({"status": "error", "message": "User belum login."}, status=401)
            try:
                if request.content_type == 'application/json':
                    data = json.loads(request.body)
                    item = Item.objects.create(
                        user=user,
                        name=data.get("name"),
                        price=int(data.get("price", 0)),
                        description=data.get("description", ""),
                        category=data.get("category", "Others"),
                        image=data.get("image") or None,
                    )
                else:
                    # Multipart upload dari Flutter (Choose File)
                    item = Item.objects.create(
                        user=user,
                        name=request.POST.get("name"),
                        price=int(request.POST.get("price", 0)),
                        description=request.POST.get("description", ""),
                        category=request.POST.get("category", "Others"),
                        image=request.FILES.get("image"),
                    )
                return JsonResponse({"status": "success", "id": str(item.id)}, status=201)
            except Exception as e:
                return JsonResponse({"status": "error", "message": str(e)}, status=400)

        if not request.user.is_authenticated:
            return redirect('/login/')
        form = ItemForm(request.POST, request.FILES)
        if form.is_valid():
            item = form.save(commit=False)
            item.user = request.user
            item.save()
            messages.success(request, "Item succesfully added!")
            return redirect('items:my_marketplace')
    else:
        if not request.user.is_authenticated:
            return redirect('/login/')
        form = ItemForm()

    return render(request, 'item_form.html', {'form': form})


#karen
@csrf_exempt
def edit_item(request, id):
    is_flutter = (
        request.content_type == 'application/json'
        or request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        or request.headers.get('Authorization', '').startswith('Token ')
    )

    if request.method == 'POST' and is_flutter:
        user = _resolve_user(request)
        if not user:
            return JsonResponse({"status": "error", "message": "User belum login."}, status=401)
        item = get_object_or_404(Item, id=id, user=user)
        try:
            if request.content_type == 'application/json':
                data = json.loads(request.body)
                item.name = data.get("name", item.name)
                item.price = int(data.get("price", item.price))
                item.description = data.get("description", item.description)
                item.category = data.get("category", item.category)
                if "image" in data:
                    item.image = data.get("image") or None
            else:
                # Multipart upload / delete image dari Flutter
                item.name = request.POST.get("name", item.name)
                item.price = int(request.POST.get("price", item.price))
                item.description = request.POST.get("description", item.description)
                item.category = request.POST.get("category", item.category)

                if request.POST.get("delete_image") == "true":
                    if item.image:
                        item.image.delete(save=False)
                    item.image = None
                elif "image" in request.FILES:
                    if item.image:
                        item.image.delete(save=False)
                    item.image = request.FILES["image"]

            item.save()
            return JsonResponse({"status": "success", "id": str(item.id)}, status=200)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=400)

    if not request.user.is_authenticated:
        return redirect('/login/')
    item = get_object_or_404(Item, id=id, user=request.user)
    if request.method == 'POST':
        form = ItemForm(request.POST, request.FILES, instance=item)
        if form.is_valid():
            form.save()
            messages.success(request, "Item successfully updated!")
            return redirect('items:my_marketplace')
    else:
        form = ItemForm(instance=item)

    return render(request, 'item_form.html', {'form': form, 'item': item})

#karen
@csrf_exempt
def delete_item(request, id):
    is_flutter = (
        request.content_type == 'application/json'
        or request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        or request.headers.get('Authorization', '').startswith('Token ')
    )
    user = _resolve_user(request)
    if not user:
        if is_flutter:
            return JsonResponse({"status": "error", "message": "User belum login."}, status=401)
        return redirect('/login/')

    item = get_object_or_404(Item, id=id, user=user)
    if request.method == 'POST':
        item.delete()
        if is_flutter:
            return JsonResponse({"status": "success"}, status=200)
        return redirect('items:my_marketplace')

    return redirect('items:show_marketplace')

@csrf_exempt
@require_POST
def delete_item_ajax(request, id):
    user = _resolve_user(request)
    if not user:
        return JsonResponse({"message": "User belum login."}, status=401)

    item = Item.objects.filter(id=id).first()
    
    if not item:
        return JsonResponse({"message": "Item already deleted or not found."}, status=404)
        
    if item.user != user:
        return JsonResponse({"message": "You don't have permission to delete this item."}, status=403)

    item.delete()
    return JsonResponse({"message": "Item deleted successfully!"}, status=200)

@require_GET
def get_items_json(request):
    title_query = request.GET.get("title", "").strip()

    items = Item.objects.select_related("user").prefetch_related("liked_by", "disliked_by").exclude(order__status='PAID')

    if title_query:
        items = items.filter(name__icontains=title_query)

    data = []
    for item in items:
        liked_users = item.liked_by.all()
        disliked_users = item.disliked_by.all()
        is_liked = request.user in liked_users \
            if request.user.is_authenticated and not request.user in disliked_users \
            else False
        is_disliked = request.user in disliked_users \
            if request.user.is_authenticated and not request.user in liked_users \
            else False

        data.append({
            "pk": str(item.id),
            "user_id": str(item.user.id),
            "fields": {
                "name": item.name,
                "price": item.price,
                "seller": item.user.username,
                "description": item.description,
                "category": item.category,
                "image": item.image.url if item.image else '',
                "like_count": liked_users.count(),
                "is_liked": is_liked,
                "dislike_count": disliked_users.count(),
                "is_disliked": is_disliked,
            }
        })

    return JsonResponse(data, safe=False)

#DRF-based

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([AllowAny])
def item_list_drf(request):
    items = (
        Item.objects.select_related('user')
        .prefetch_related('liked_by', 'disliked_by')
        .exclude(order__status='PAID')
        .order_by('-id')
    )
    serializer = ItemSerializer(items, many=True, context={'request': request})
    return Response(serializer.data)

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def my_items_drf(request):
    items = (
        Item.objects.select_related('user')
        .prefetch_related('liked_by', 'disliked_by')
        .filter(user=request.user)
        .order_by('-id')
    )
    serializer = ItemSerializer(items, many=True, context={'request': request})
    return Response(serializer.data)