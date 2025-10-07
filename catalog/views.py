from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth import login
from django.contrib import messages
from decimal import Decimal
from django.contrib.admin.views.decorators import staff_member_required
from .models import Promotion
import json
from django.contrib.auth import login as auth_login
from django.contrib.auth.forms import AuthenticationForm
from django.db.models import Count
import requests
from django.urls import reverse

from .models import Product, Family, Recommendation, Order, OrderItem

# ===================== Home =====================
def home(request): 
    cart_count = 0
    if request.user.is_authenticated:
        active_order = Order.objects.filter(user=request.user, is_ordered=False).first()
        if active_order:
            cart_count = active_order.items.count()
    
    families = Family.objects.prefetch_related('products').all()

    return render(request, 'catalog/base.html', {
        'families': families,
        'cart_count': cart_count
    })


# ===================== Account =====================
@login_required
def account(request):
    orders = request.user.orders.all().order_by('-created_at')
    return render(request, 'catalog/account.html', {'orders': orders})

@login_required
def order_detail(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    for item in order.items.all():
        item.total_price = item.price * item.quantity 
    return render(request, 'catalog/order_detail.html', {'order': order})

def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)
    return render(request, 'catalog/product_detail.html', {'product': product})

# ===================== Cart =====================
@login_required
def get_cart(request):
    """Renvoie le panier en JSON pour l'utilisateur connecté"""
    order, created = Order.objects.get_or_create(user=request.user, is_ordered=False)
    cart_items = [
        {
            "id": item.product.id,
            "name": item.product.name,
            "price": float(item.product.price),
            "quantity": item.quantity
        }
        for item in order.items.all()
    ]
    return JsonResponse({'cart': cart_items})



@require_POST
@login_required
def add_to_cart(request):
    product_id = request.POST.get('product_id')
    if not product_id:
        return JsonResponse({'error': 'No product_id'}, status=400)
    try:
        product = Product.objects.get(pk=product_id)
    except Product.DoesNotExist:
        return JsonResponse({'error': 'Product not found'}, status=404)

    # commande en cours (panier)
    order, created = Order.objects.get_or_create(user=request.user, is_ordered=False)

    # item dans la commande
    item, created_item = OrderItem.objects.get_or_create(
        order=order,
        product=product,
        defaults={'quantity': 1, 'price': product.price}
    )
    if not created_item:
        item.quantity += 1
        item.save()

    # --- Recommandations : chercher d'abord par produit, sinon par famille ---
    recs = Product.objects.none()
    rec_qs = Recommendation.objects.filter(active=True, source_product=product)
    if rec_qs.exists():
        recs = rec_qs.first().recommended_products.filter(recommendable=True)
    else:
        rec_qs = Recommendation.objects.filter(active=True, source_family=product.family)
        if rec_qs.exists():
            recs = rec_qs.first().recommended_products.filter(recommendable=True)

    recommendations = []
    for r in recs:
        recommendations.append({
            'id': r.id,
            'name': r.name,
            'price': float(r.price)
        })

    data = {
        'added': True,
        'product': {'id': product.id, 'name': product.name, 'price': float(product.price)},
        'recommendations': recommendations
    }
    return JsonResponse(data)
# ===================== Checkout =====================
from decimal import Decimal
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from .models import Order, OrderItem, Product
@login_required
def order_summary(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, 'catalog/order_summary.html', {'order': order})

@login_required
def delete_order(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    order.delete()
    return redirect('catalog:my_orders')

@login_required
def checkout(request):
    if request.method == 'POST':
        data = json.loads(request.body)
        cart = data.get('cart', [])

        total = sum(Decimal(p['price']) * p.get('quantity', 1) for p in cart)

        # Supprime uniquement la commande non finalisée existante (panier)
        Order.objects.filter(user=request.user, is_ordered=False).delete()

        # Crée une nouvelle commande finale
        order = Order.objects.create(
            user=request.user,
            total_price=total,
            is_ordered=True,
            paid=True,  # si payé immédiatement
            status="pending"
        )

        for p in cart:
            OrderItem.objects.create(
                order=order,
                product_id=p['id'],
                quantity=p.get('quantity', 1),
                price=Decimal(p['price'])
            )

        # NOTCHPAY
        url = "https://api.notchpay.co/payments"
        headers = {
            "Authorization": "pk_test.tavxzM2sZKxs0AxCcAemD0ClHo1uR2lbAkQbT6C7mLoVfpdMC4ab3A84V4zY5e0vkiLtO6wweGT86gxmzbbFizjT1IolR17gp6ddq9XWwtYieTNO3mimUoDUqL5Ai",
            "Content-Type": "application/json"
        }

        payload = {
            "amount": str(order.total_price),
            "currency": "XAF",
            "customer": {
                "name": order.user.username,   
                "email": order.user.email,   
            },
            "description": f"Payment for Order #{order.pk}",
            "callback": request.build_absolute_uri(reverse("catalog:order_confirmation",  kwargs={'order_id': order.pk})),
            "reference": f"order_{order.pk}"
        }

        response = requests.post(url, json=payload, headers=headers)
        if response.status_code == 201:
            data = response.json()
            return JsonResponse({"authorization_url": data.get("authorization_url"), 'success': True, 'order_id': order.id})
        else:
            return JsonResponse({"error": response.text})

    return render(request, 'catalog/checkout.html')



@login_required
def order_confirmation(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    items = order.items.all()
    order.status = 'managed'
    return render(request, 'catalog/order_confirmation.html', {
        'order': order,
        'cart_items': items,
    })


# ===================== Auth =====================
def register_view(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Votre inscription a réussi ! Vous pouvez maintenant vous connecter.")
            return redirect('catalog:login')
    else:
        form = UserCreationForm()
    return render(request, 'catalog/register.html', {'form': form})

from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth import login
from django.shortcuts import render, redirect
from catalog.models import Family

def login_view(request):
    families = Family.objects.prefetch_related('products').all()
    next_url = request.GET.get('next', 'catalog:home')

    if request.method == 'POST':
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            auth_login(request, user)

            # Redirection selon le rôle
            if user.is_staff:
                return redirect('/admin/')
            else:
                return redirect(next_url)
    else:
        form = AuthenticationForm()
    
    return render(request, 'catalog/login.html', {'form': form, 'families': families})



@staff_member_required
def activate_order(request, order_id):
    order = get_object_or_404(Order, id=order_id, status='pending')
    order.status = 'active'
    order.save()
    return redirect('catalog:order_detail', order_id=order.id)

@staff_member_required
def manage_order(request, order_id):
    order = get_object_or_404(Order, id=order_id, status='active')
    order.status = 'managed'
    order.save()
    return redirect('catalog:order_detail', order_id=order.id)

@login_required
def my_orders(request):
    orders = Order.objects.filter(user=request.user, is_ordered=True).order_by('-created_at')
    total_orders = orders.count()
    pending_orders = orders.filter(status='pending').count()
    managed_orders = orders.filter(status='managed').count()
    print(orders)  # juste pour vérifier dans la console
    return render(request, 'catalog/my_orders.html', {
        'orders': orders,
        'total_orders': total_orders,
        'pending_orders': pending_orders,
        'managed_orders': managed_orders
    })

@login_required
def delete_all_managed_orders(request):
    if request.method == 'POST':
        request.user.orders.filter(status='managed').delete()
    return redirect('catalog:my_orders')

@login_required
def cancel_order(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)

    # On n'annule que si la commande n'est pas gérée
    if order.status in ['pending', 'active']:
        order.delete()  # tu peux créer ce statut ou supprimer la commande
      
        messages.success(request, "La commande a été annulée avec succès.")
    else:
        messages.error(request, "Impossible d'annuler cette commande.")

    return redirect('catalog:my_orders')


@login_required
def get_smart_recommendations(request):
    user = request.user

    # Produits déjà achetés par cet utilisateur
    purchased_ids = list(
        OrderItem.objects.filter(
            order__user=user,
            order__is_ordered=True
        ).values_list('product_id', flat=True)
    )

    recs = Product.objects.none()  # initialisation vide

    if not purchased_ids:
        # 1️⃣ Si aucun achat → recommander les produits les plus vendus
        recs = (
            Product.objects.filter(recommendable=True)
            .annotate(purchase_count=Count('orderitem'))
            .order_by('-purchase_count')[:6]
        )
    else:
        # 2️⃣ Produits liés via la table Recommendation
        recs = Product.objects.filter(
            recommended_by__source_product__in=purchased_ids,
            recommendable=True
        ).distinct()

        # 3️⃣ Produits souvent achetés ensemble par d'autres utilisateurs
        co_purchased_ids = list(
            OrderItem.objects.filter(
                order__items__product_id__in=purchased_ids,
                order__is_ordered=True
            )
            .exclude(product_id__in=purchased_ids)
            .values('product_id')
            .annotate(count=Count('product_id'))
            .order_by('-count')
            .values_list('product_id', flat=True)
        )
        co_purchased = Product.objects.filter(id__in=co_purchased_ids)

        # 4️⃣ Produits de la même famille
        same_family = Product.objects.filter(
            family__products__id__in=purchased_ids,
            recommendable=True
        ).exclude(id__in=purchased_ids)

        # Fusionner tout
        recs = list(recs) + list(co_purchased) + list(same_family)

        # 5️⃣ Compléter avec les produits populaires si pas assez
        if len(recs) < 6:
            popular_products = (
                Product.objects.filter(recommendable=True)
                .annotate(purchase_count=Count('orderitem'))
                .exclude(id__in=purchased_ids)
                .order_by('-purchase_count')[:6 - len(recs)]
            )
            recs += list(popular_products)

        # Supprimer doublons et limiter à 6
        recs = list({p.id: p for p in recs}.values())[:6]

    # Format JSON
    data = {
        'recommendations': [
            {
                "id": p.id,
                "name": p.name,
                "price": float(p.price),
                "image": p.image.url if p.image else "https://via.placeholder.com/100x100.png?text=No+Image"
            }
            for p in recs
        ]
    }
    return JsonResponse(data)






def get_active_promotions(request): 
    promotions = Promotion.objects.filter(active=True)
    data = []
    for promo in promotions:
        product = promo.product
        discounted_price = product.price * (100 - promo.discount_percentage) // 100
        data.append({
            "product_name": product.name,                  # Nom du produit
            "original_price": float(product.price),        # Prix original
            "discounted_price": float(discounted_price),  # Prix après réduction
            "product_id": product.id,
            "image": product.image.url if product.image else "https://via.placeholder.com/50x50.png?text=?",
            "start_date": promo.start_date.strftime('%d/%m/%Y') if promo.start_date else "",
            "end_date": promo.end_date.strftime('%d/%m/%Y') if promo.end_date else "",
            "discount_percentage": promo.discount_percentage
        })
    return JsonResponse({"promotions": data})


def role_required(view_func):
    def wrapper(request, *args, **kwargs):
        if request.user.is_authenticated:
            if request.user.is_staff:
                return redirect('/admin/')
            else:
                return redirect('catalog:home')
        return view_func(request, *args, **kwargs)
    return wrapper

