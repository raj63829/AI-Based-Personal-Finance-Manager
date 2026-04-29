from django.urls import path
from . import views

urlpatterns = [
    # Auth
    path('', views.login_view, name='home'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Dashboard
    path('dashboard/', views.dashboard, name='dashboard'),

    # Transactions
    path('transactions/', views.transaction_list, name='transactions'),
    path('transactions/add/', views.add_transaction, name='add_transaction'),
    path('transactions/<int:pk>/edit/', views.edit_transaction, name='edit_transaction'),
    path('transactions/<int:pk>/delete/', views.delete_transaction, name='delete_transaction'),
    path('transactions/upload/', views.upload_csv, name='upload_csv'),
    path('transactions/export/', views.export_csv, name='export_csv'),

    # Budget
    path('budget/', views.budget_list, name='budgets'),
    path('budget/add/', views.add_budget, name='add_budget'),
    path('budget/<int:pk>/delete/', views.delete_budget, name='delete_budget'),

    # Savings Goals
    path('savings/', views.savings_goals, name='savings_goals'),
    path('savings/add/', views.add_savings_goal, name='add_savings_goal'),
    path('savings/<int:pk>/update/', views.update_savings_goal, name='update_savings_goal'),

    # AI Analytics
    path('analytics/', views.ai_analytics, name='ai_analytics'),

    # API
    path('api/monthly/', views.api_monthly_data, name='api_monthly'),
    path('api/categories/', views.api_category_data, name='api_categories'),
    path('api/autocategorize/', views.api_autocategorize, name='api_autocategorize'),
]
