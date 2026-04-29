from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    monthly_budget = models.FloatField(default=50000.0)
    currency = models.CharField(max_length=10, default='INR')
    avatar_color = models.CharField(max_length=7, default='#6C63FF')

    def __str__(self):
        return f"{self.user.username}'s Profile"


class Category(models.Model):
    CATEGORY_TYPES = [
        ('expense', 'Expense'),
        ('income', 'Income'),
        ('both', 'Both'),
    ]
    name = models.CharField(max_length=100)
    icon = models.CharField(max_length=50, default='tag')
    color = models.CharField(max_length=7, default='#6C63FF')
    category_type = models.CharField(max_length=10, choices=CATEGORY_TYPES, default='expense')
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)

    class Meta:
        verbose_name_plural = 'Categories'

    def __str__(self):
        return self.name


class Transaction(models.Model):
    TRANSACTION_TYPES = [
        ('Income', 'Income'),
        ('Expense', 'Expense'),
    ]
    PAYMENT_METHODS = [
        ('Cash', 'Cash'),
        ('Credit Card', 'Credit Card'),
        ('Debit Card', 'Debit Card'),
        ('UPI', 'UPI'),
        ('Net Banking', 'Net Banking'),
        ('Wallet', 'Wallet'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transactions')
    date = models.DateField(default=timezone.now)
    category = models.CharField(max_length=100)
    description = models.CharField(max_length=200, blank=True)
    amount = models.FloatField()
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    payment_method = models.CharField(max_length=50, choices=PAYMENT_METHODS, default='Cash')
    merchant = models.CharField(max_length=100, blank=True)
    balance_after_transaction = models.FloatField(default=0.0)
    is_recurring = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-created_at']

    def __str__(self):
        return f"{self.category} - {self.amount} ({self.transaction_type})"


class Budget(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='budgets')
    category = models.CharField(max_length=100)
    monthly_limit = models.FloatField()
    month = models.IntegerField()
    year = models.IntegerField()
    alert_threshold = models.FloatField(default=80.0)  # % threshold for alert

    class Meta:
        unique_together = ['user', 'category', 'month', 'year']

    def __str__(self):
        return f"{self.category} - {self.monthly_limit}"

    def get_spent(self):
        from django.db.models import Sum
        spent = Transaction.objects.filter(
            user=self.user,
            category=self.category,
            transaction_type='Expense',
            date__month=self.month,
            date__year=self.year
        ).aggregate(total=Sum('amount'))['total'] or 0
        return spent

    def get_percentage(self):
        spent = self.get_spent()
        if self.monthly_limit > 0:
            return round((spent / self.monthly_limit) * 100, 1)
        return 0


class SavingsGoal(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='savings_goals')
    name = models.CharField(max_length=200)
    target_amount = models.FloatField()
    current_amount = models.FloatField(default=0.0)
    target_date = models.DateField()
    icon = models.CharField(max_length=50, default='piggy-bank')
    color = models.CharField(max_length=7, default='#10b981')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    def get_progress(self):
        if self.target_amount > 0:
            return round((self.current_amount / self.target_amount) * 100, 1)
        return 0

    def remaining(self):
        return self.target_amount - self.current_amount


class AIRecommendation(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='recommendations')
    title = models.CharField(max_length=200)
    message = models.TextField()
    recommendation_type = models.CharField(max_length=50)  # warning, tip, success
    category = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title
