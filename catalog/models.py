from django.db import models
from django.contrib.auth.models import User


class Family(models.Model):
    name = models.CharField(max_length=200)
    image = models.ImageField(upload_to='families/', blank=True, null=True)

    def __str__(self): return self.name

class Product(models.Model):
    name = models.CharField(max_length=200)
    family = models.ForeignKey(Family, related_name='products', on_delete=models.CASCADE)
    description = models.TextField(blank=True) 
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    recommendable = models.BooleanField(default=True)
    image = models.ImageField(upload_to='products/', blank=True, null=True)
    def __str__(self): return self.name

class Recommendation(models.Model):
    source_product = models.ForeignKey(Product, null=True, blank=True, related_name='recommendation_configs', on_delete=models.CASCADE)
    source_family = models.ForeignKey(Family, null=True, blank=True, related_name='recommendation_configs', on_delete=models.CASCADE)
    recommended_products = models.ManyToManyField(Product, related_name='recommended_by')
    active = models.BooleanField(default=True)
    def __str__(self): return f"Reco pour {self.source_product or self.source_family}"

class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('active', 'Activé'),
        ('managed', 'Gérée'),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    created_at = models.DateTimeField(auto_now_add=True)
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    paid = models.BooleanField(default=False)
    is_ordered = models.BooleanField(default=False)
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='pending'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return f"Order {self.id} by {self.user.username}"
    def __str__(self): return f"Commande #{self.id} - {self.user.username}"

class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    def __str__(self): return f"{self.product.name} x {self.quantity}"


# models.py (ajouts)
class Promotion(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='promotions')
    title = models.CharField(max_length=200)
    discount_percentage = models.PositiveIntegerField(default=0)  # ex: 20 pour 20%
    active = models.BooleanField(default=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"{self.title} - {self.product.name}"

    def get_discounted_price(self):
        if self.discount_percentage > 0:
            return self.product.price * (1 - self.discount_percentage / 100)
        return self.product.price


# Recommandations intelligentes basées sur l’historique d’achat
class SmartRecommendation(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='smart_recommendations')
    recommended_products = models.ManyToManyField(Product, related_name='recommended_to_users')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Smart Reco pour {self.user.username}"
