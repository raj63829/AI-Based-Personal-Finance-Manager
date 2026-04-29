from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.db.models import Sum, Count, Avg
from django.utils import timezone
from django.core.paginator import Paginator
import json
import csv
import io
import calendar

from .models import Transaction, Budget, SavingsGoal, UserProfile, AIRecommendation
from .forms import (CustomUserCreationForm, CustomAuthenticationForm,
                    TransactionForm, BudgetForm, SavingsGoalForm,
                    CSVUploadForm, UserProfileForm)
from .ml_model import (analyze_spending_patterns, predict_next_month_expenses,
                       detect_anomalies, generate_ai_recommendations,
                       get_financial_summary, import_csv_dataset,
                       categorize_transaction_ai)


# ─── Auth Views ───────────────────────────────────────────────────────────────

def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            UserProfile.objects.create(user=user)
            login(request, user)
            messages.success(request, f'Welcome, {user.first_name}! Your account is ready.')
            return redirect('dashboard')
    else:
        form = CustomUserCreationForm()
    return render(request, 'finance/auth/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = CustomAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect(request.GET.get('next', 'dashboard'))
        else:
            messages.error(request, 'Invalid username or password.')
    else:
        form = CustomAuthenticationForm()
    return render(request, 'finance/auth/login.html', {'form': form})


def logout_view(request):
    logout(request)
    return redirect('login')


# ─── Dashboard ────────────────────────────────────────────────────────────────

@login_required
def dashboard(request):
    user = request.user
    summary = get_financial_summary(user)
    recent_transactions = Transaction.objects.filter(user=user)[:10]
    recommendations = generate_ai_recommendations(user)
    anomalies = detect_anomalies(user)

    # Budget status
    today = timezone.now().date()
    budgets = Budget.objects.filter(
        user=user, month=today.month, year=today.year
    )

    # Savings goals
    savings_goals = SavingsGoal.objects.filter(user=user)[:4]

    context = {
        'summary': summary,
        'recent_transactions': recent_transactions,
        'recommendations': recommendations,
        'anomalies': anomalies[:3],
        'budgets': budgets,
        'savings_goals': savings_goals,
        'monthly_trend_json': json.dumps(summary.get('monthly_trend', [])),
        'category_json': json.dumps([
            {'category': c['category'], 'total': float(c['total'])}
            for c in summary.get('category_breakdown', [])
        ]),
    }
    return render(request, 'finance/dashboard.html', context)


# ─── Transactions ─────────────────────────────────────────────────────────────

@login_required
def transaction_list(request):
    transactions = Transaction.objects.filter(user=request.user)

    # Filters
    t_type = request.GET.get('type', '')
    category = request.GET.get('category', '')
    month = request.GET.get('month', '')
    year = request.GET.get('year', '')

    if t_type:
        transactions = transactions.filter(transaction_type=t_type)
    if category:
        transactions = transactions.filter(category=category)
    if month:
        transactions = transactions.filter(date__month=int(month))
    if year:
        transactions = transactions.filter(date__year=int(year))

    # Summary
    income_total = transactions.filter(transaction_type='Income').aggregate(Sum('amount'))['amount__sum'] or 0
    expense_total = transactions.filter(transaction_type='Expense').aggregate(Sum('amount'))['amount__sum'] or 0

    # Paginate
    paginator = Paginator(transactions, 20)
    page_num = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_num)

    categories = Transaction.objects.filter(
        user=request.user
    ).values_list('category', flat=True).distinct()

    context = {
        'page_obj': page_obj,
        'income_total': income_total,
        'expense_total': expense_total,
        'net': income_total - expense_total,
        'categories': categories,
        'filters': {'type': t_type, 'category': category, 'month': month, 'year': year},
    }
    return render(request, 'finance/transactions/list.html', context)


@login_required
def add_transaction(request):
    if request.method == 'POST':
        form = TransactionForm(request.POST)
        if form.is_valid():
            transaction = form.save(commit=False)
            transaction.user = request.user
            # AI auto-categorize if category empty
            if not transaction.category:
                transaction.category = categorize_transaction_ai(
                    transaction.description, transaction.merchant
                )
            transaction.save()
            messages.success(request, 'Transaction added successfully!')
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': True})
            return redirect('transactions')
    else:
        form = TransactionForm(initial={'date': timezone.now().date()})

    categories = [
        'Food & Dining', 'Transport', 'Shopping', 'Entertainment',
        'Healthcare', 'Utilities', 'Education', 'Groceries',
        'Salary', 'Freelance', 'Investment Returns', 'Savings & Investment', 'Other'
    ]
    return render(request, 'finance/transactions/add.html', {'form': form, 'categories': categories})


@login_required
def edit_transaction(request, pk):
    transaction = get_object_or_404(Transaction, pk=pk, user=request.user)
    if request.method == 'POST':
        form = TransactionForm(request.POST, instance=transaction)
        if form.is_valid():
            form.save()
            messages.success(request, 'Transaction updated!')
            return redirect('transactions')
    else:
        form = TransactionForm(instance=transaction)
    return render(request, 'finance/transactions/edit.html', {'form': form, 'transaction': transaction})


@login_required
def delete_transaction(request, pk):
    transaction = get_object_or_404(Transaction, pk=pk, user=request.user)
    if request.method == 'POST':
        transaction.delete()
        messages.success(request, 'Transaction deleted.')
        return redirect('transactions')
    return render(request, 'finance/transactions/delete_confirm.html', {'transaction': transaction})


@login_required
def upload_csv(request):
    if request.method == 'POST':
        form = CSVUploadForm(request.POST, request.FILES)
        if form.is_valid():
            csv_file = request.FILES['csv_file']
            # Save temporarily
            import tempfile, os
            with tempfile.NamedTemporaryFile(delete=False, suffix='.csv') as f:
                for chunk in csv_file.chunks():
                    f.write(chunk)
                tmp_path = f.name
            result = import_csv_dataset(tmp_path, request.user)
            os.unlink(tmp_path)
            if result['success']:
                messages.success(request, f"Imported {result['created']} transactions successfully!")
            else:
                messages.error(request, f"Error: {result.get('error', 'Unknown error')}")
            return redirect('transactions')
    else:
        form = CSVUploadForm()
    return render(request, 'finance/transactions/upload.html', {'form': form})


@login_required
def export_csv(request):
    transactions = Transaction.objects.filter(user=request.user)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="transactions.csv"'
    writer = csv.writer(response)
    writer.writerow(['Date', 'Category', 'Description', 'Amount', 'Type',
                     'Payment Method', 'Merchant', 'Balance After'])
    for t in transactions:
        writer.writerow([t.date, t.category, t.description, t.amount,
                         t.transaction_type, t.payment_method, t.merchant,
                         t.balance_after_transaction])
    return response


# ─── Budget ───────────────────────────────────────────────────────────────────

@login_required
def budget_list(request):
    today = timezone.now().date()
    budgets = Budget.objects.filter(
        user=request.user, month=today.month, year=today.year
    )
    return render(request, 'finance/budget/list.html', {
        'budgets': budgets,
        'current_month': calendar.month_name[today.month],
        'current_year': today.year,
    })


@login_required
def add_budget(request):
    today = timezone.now().date()
    if request.method == 'POST':
        form = BudgetForm(request.POST)
        if form.is_valid():
            budget = form.save(commit=False)
            budget.user = request.user
            budget.save()
            messages.success(request, 'Budget created!')
            return redirect('budgets')
    else:
        form = BudgetForm(initial={'month': today.month, 'year': today.year})
    categories = [
        'Food & Dining', 'Transport', 'Shopping', 'Entertainment',
        'Healthcare', 'Utilities', 'Education', 'Groceries', 'Other'
    ]
    return render(request, 'finance/budget/add.html', {'form': form, 'categories': categories})


@login_required
def delete_budget(request, pk):
    budget = get_object_or_404(Budget, pk=pk, user=request.user)
    budget.delete()
    messages.success(request, 'Budget removed.')
    return redirect('budgets')


# ─── Savings Goals ────────────────────────────────────────────────────────────

@login_required
def savings_goals(request):
    goals = SavingsGoal.objects.filter(user=request.user)
    return render(request, 'finance/savings/list.html', {'goals': goals})


@login_required
def add_savings_goal(request):
    if request.method == 'POST':
        form = SavingsGoalForm(request.POST)
        if form.is_valid():
            goal = form.save(commit=False)
            goal.user = request.user
            goal.save()
            messages.success(request, 'Savings goal created!')
            return redirect('savings_goals')
    else:
        form = SavingsGoalForm()
    return render(request, 'finance/savings/add.html', {'form': form})


@login_required
def update_savings_goal(request, pk):
    goal = get_object_or_404(SavingsGoal, pk=pk, user=request.user)
    if request.method == 'POST':
        amount = float(request.POST.get('amount', 0))
        goal.current_amount = min(goal.target_amount, goal.current_amount + amount)
        goal.save()
        messages.success(request, f'Added ₹{amount:.0f} to {goal.name}!')
    return redirect('savings_goals')


# ─── AI Analytics ─────────────────────────────────────────────────────────────

@login_required
def ai_analytics(request):
    patterns = analyze_spending_patterns(request.user)
    predictions = predict_next_month_expenses(request.user)
    anomalies = detect_anomalies(request.user)
    recommendations = generate_ai_recommendations(request.user)

    context = {
        'patterns': patterns,
        'predictions': predictions,
        'anomalies': anomalies,
        'recommendations': recommendations,
        'patterns_json': json.dumps({
            'category_totals': {
                k: float(v) for k, v in (
                    patterns.get('category_spending', {}).get('total', {}) or {}
                ).items()
            },
            'day_of_week': patterns.get('day_of_week', {}),
            'payment_methods': {k: float(v) for k, v in patterns.get('payment_methods', {}).items()},
        }),
        'predictions_json': json.dumps({k: float(v) for k, v in predictions.items()}),
    }
    return render(request, 'finance/analytics/ai_analytics.html', context)


# ─── API Endpoints (JSON) ─────────────────────────────────────────────────────

@login_required
def api_monthly_data(request):
    summary = get_financial_summary(request.user)
    return JsonResponse({'monthly_trend': summary['monthly_trend']})


@login_required
def api_category_data(request):
    summary = get_financial_summary(request.user)
    return JsonResponse({'categories': summary['category_breakdown']})


@login_required
def api_autocategorize(request):
    """AI auto-categorization endpoint"""
    description = request.GET.get('description', '')
    merchant = request.GET.get('merchant', '')
    category = categorize_transaction_ai(description, merchant)
    return JsonResponse({'category': category})
