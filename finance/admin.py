from django.contrib import admin
from .models import Transaction, Budget, SavingsGoal, UserProfile, AIRecommendation, Category

@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ['user', 'date', 'category', 'amount', 'transaction_type', 'payment_method']
    list_filter = ['transaction_type', 'category', 'payment_method']
    search_fields = ['description', 'merchant', 'category']
    date_hierarchy = 'date'

@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ['user', 'category', 'monthly_limit', 'month', 'year']

@admin.register(SavingsGoal)
class SavingsGoalAdmin(admin.ModelAdmin):
    list_display = ['user', 'name', 'target_amount', 'current_amount', 'target_date']

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'monthly_budget', 'currency']

admin.site.register(AIRecommendation)
admin.site.register(Category)
