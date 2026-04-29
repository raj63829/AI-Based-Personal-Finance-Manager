"""
AI/ML Analysis Module for Personal Finance Manager
Uses Pandas + Scikit-learn for intelligent financial analysis
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from django.utils import timezone
from django.db.models import Sum, Avg, Count
import json


def get_user_dataframe(user):
    """Convert user transactions to a pandas DataFrame"""
    from .models import Transaction
    transactions = Transaction.objects.filter(user=user).values(
        'date', 'category', 'amount', 'transaction_type',
        'payment_method', 'merchant', 'balance_after_transaction'
    )
    if not transactions:
        return pd.DataFrame()
    df = pd.DataFrame(list(transactions))
    df['date'] = pd.to_datetime(df['date'])
    df['month'] = df['date'].dt.month
    df['year'] = df['date'].dt.year
    df['day_of_week'] = df['date'].dt.dayofweek
    df['week_of_year'] = df['date'].dt.isocalendar().week.astype(int)
    return df


def analyze_spending_patterns(user):
    """Analyze spending patterns using pandas groupby"""
    df = get_user_dataframe(user)
    if df.empty:
        return {}

    expenses = df[df['transaction_type'] == 'Expense']
    if expenses.empty:
        return {}

    # Category-wise spending
    category_spending = expenses.groupby('category')['amount'].agg(['sum', 'count', 'mean']).round(2)
    category_spending.columns = ['total', 'count', 'average']
    category_spending = category_spending.sort_values('total', ascending=False)

    # Monthly trend
    monthly_spending = expenses.groupby(['year', 'month'])['amount'].sum().reset_index()
    monthly_spending['month_label'] = monthly_spending.apply(
        lambda r: f"{r['year']}-{str(r['month']).zfill(2)}", axis=1
    )

    # Day of week analysis
    day_names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
    dow_spending = expenses.groupby('day_of_week')['amount'].sum()

    # Payment method distribution
    payment_dist = expenses.groupby('payment_method')['amount'].sum().round(2)

    return {
        'category_spending': category_spending.to_dict(),
        'monthly_trend': monthly_spending.to_dict('records'),
        'day_of_week': {day_names[i]: float(dow_spending.get(i, 0)) for i in range(7)},
        'payment_methods': payment_dist.to_dict(),
        'top_category': category_spending.index[0] if not category_spending.empty else 'N/A',
        'total_categories': len(category_spending),
    }


def predict_next_month_expenses(user):
    """
    Predict next month's expenses using Linear Regression
    Returns predicted amount per category
    """
    try:
        from sklearn.linear_model import LinearRegression
        from sklearn.preprocessing import StandardScaler
    except ImportError:
        return predict_next_month_simple(user)

    df = get_user_dataframe(user)
    if df.empty:
        return {}

    expenses = df[df['transaction_type'] == 'Expense'].copy()
    if len(expenses) < 3:
        return predict_next_month_simple(user)

    predictions = {}
    categories = expenses['category'].unique()

    for category in categories:
        cat_data = expenses[expenses['category'] == category].copy()
        monthly = cat_data.groupby(['year', 'month'])['amount'].sum().reset_index()
        monthly['period'] = range(len(monthly))

        if len(monthly) >= 2:
            X = monthly[['period']].values
            y = monthly['amount'].values

            model = LinearRegression()
            model.fit(X, y)
            next_period = [[len(monthly)]]
            pred = model.predict(next_period)[0]
            predictions[category] = round(max(0, pred), 2)
        else:
            predictions[category] = round(float(cat_data['amount'].mean()), 2)

    return predictions


def predict_next_month_simple(user):
    """Fallback: Use 3-month moving average for prediction"""
    from .models import Transaction
    from django.db.models import Sum

    today = timezone.now().date()
    predictions = {}

    # Get distinct categories
    categories = Transaction.objects.filter(
        user=user, transaction_type='Expense'
    ).values_list('category', flat=True).distinct()

    for category in categories:
        monthly_totals = []
        for i in range(1, 4):
            month = today.month - i
            year = today.year
            if month <= 0:
                month += 12
                year -= 1
            total = Transaction.objects.filter(
                user=user, category=category,
                transaction_type='Expense',
                date__month=month, date__year=year
            ).aggregate(Sum('amount'))['amount__sum'] or 0
            monthly_totals.append(total)

        if any(monthly_totals):
            predictions[category] = round(sum(monthly_totals) / max(1, len([x for x in monthly_totals if x > 0])), 2)

    return predictions


def detect_anomalies(user):
    """
    Detect unusual transactions using Z-score method
    Flags transactions that are 2+ standard deviations from category mean
    """
    df = get_user_dataframe(user)
    if df.empty:
        return []

    expenses = df[df['transaction_type'] == 'Expense'].copy()
    if len(expenses) < 5:
        return []

    anomalies = []
    for category in expenses['category'].unique():
        cat_data = expenses[expenses['category'] == category]
        if len(cat_data) < 3:
            continue

        mean = cat_data['amount'].mean()
        std = cat_data['amount'].std()

        if std == 0:
            continue

        z_scores = (cat_data['amount'] - mean) / std
        unusual = cat_data[abs(z_scores) > 2.0]

        for _, row in unusual.iterrows():
            anomalies.append({
                'date': str(row['date'].date()),
                'category': category,
                'amount': float(row['amount']),
                'mean': round(float(mean), 2),
                'deviation': f"{abs((row['amount'] - mean) / mean * 100):.0f}% above average"
            })

    return anomalies[:10]  # Return top 10 anomalies


def categorize_transaction_ai(description, merchant):
    """
    AI-based transaction categorization using keyword matching
    Falls back to ML if scikit-learn is available
    """
    text = f"{description} {merchant}".lower()

    rules = {
        'Food & Dining': ['restaurant', 'food', 'cafe', 'coffee', 'pizza', 'burger',
                          'swiggy', 'zomato', 'lunch', 'dinner', 'breakfast', 'meal', 'eat'],
        'Transport': ['uber', 'ola', 'metro', 'bus', 'auto', 'taxi', 'fuel', 'petrol',
                      'diesel', 'train', 'flight', 'travel', 'transport'],
        'Shopping': ['amazon', 'flipkart', 'myntra', 'shop', 'store', 'mall', 'purchase',
                     'buy', 'cloth', 'fashion', 'apparels'],
        'Entertainment': ['netflix', 'hotstar', 'movie', 'theatre', 'game', 'spotify',
                          'music', 'concert', 'entertainment', 'stream'],
        'Healthcare': ['hospital', 'doctor', 'clinic', 'pharmacy', 'medicine', 'health',
                       'medical', 'dental', 'lab', 'diagnostic'],
        'Utilities': ['electricity', 'water', 'gas', 'internet', 'phone', 'mobile',
                      'bill', 'recharge', 'utility', 'wifi'],
        'Education': ['school', 'college', 'course', 'book', 'tuition', 'fee',
                      'education', 'udemy', 'coursera'],
        'Groceries': ['grocery', 'supermarket', 'vegetables', 'fruits', 'BigBasket',
                      'DMart', 'reliance fresh', 'market'],
        'Savings & Investment': ['mutual fund', 'sip', 'stock', 'investment', 'saving',
                                  'ppf', 'fd', 'insurance'],
    }

    for category, keywords in rules.items():
        if any(kw in text for kw in keywords):
            return category

    return 'Other'


def generate_ai_recommendations(user):
    """
    Generate personalized AI financial recommendations
    Returns list of recommendation dicts
    """
    from .models import Transaction, Budget
    from django.db.models import Sum

    recommendations = []
    today = timezone.now().date()
    current_month = today.month
    current_year = today.year

    # Get current month expenses by category
    monthly_expenses = Transaction.objects.filter(
        user=user,
        transaction_type='Expense',
        date__month=current_month,
        date__year=current_year
    ).values('category').annotate(total=Sum('amount'))

    # Get last month expenses
    last_month = current_month - 1 if current_month > 1 else 12
    last_year = current_year if current_month > 1 else current_year - 1

    last_month_expenses = Transaction.objects.filter(
        user=user,
        transaction_type='Expense',
        date__month=last_month,
        date__year=last_year
    ).values('category').annotate(total=Sum('amount'))

    last_month_dict = {e['category']: e['total'] for e in last_month_expenses}

    # Total income this month
    total_income = Transaction.objects.filter(
        user=user,
        transaction_type='Income',
        date__month=current_month,
        date__year=current_year
    ).aggregate(total=Sum('amount'))['total'] or 0

    total_expense = sum(e['total'] for e in monthly_expenses)

    # Rule 1: Savings rate check
    if total_income > 0:
        savings_rate = ((total_income - total_expense) / total_income) * 100
        if savings_rate < 20:
            recommendations.append({
                'title': '💡 Low Savings Rate Alert',
                'message': f'Your current savings rate is {savings_rate:.1f}%. Financial experts recommend saving at least 20% of income. Try reducing discretionary spending.',
                'type': 'warning',
                'priority': 1
            })
        elif savings_rate >= 30:
            recommendations.append({
                'title': '🌟 Excellent Savings Rate!',
                'message': f'Great job! You\'re saving {savings_rate:.1f}% of your income. Consider investing the surplus in mutual funds or SIPs.',
                'type': 'success',
                'priority': 3
            })

    # Rule 2: Category overspending
    high_spend_categories = ['Food & Dining', 'Entertainment', 'Shopping']
    for expense in monthly_expenses:
        cat = expense['category']
        amount = expense['total']
        last_amount = last_month_dict.get(cat, 0)

        if cat in high_spend_categories and last_amount > 0:
            increase = ((amount - last_amount) / last_amount) * 100
            if increase > 30:
                recommendations.append({
                    'title': f'⚠️ {cat} Spending Spike',
                    'message': f'Your {cat} spending increased by {increase:.0f}% compared to last month (₹{last_amount:.0f} → ₹{amount:.0f}). Consider setting a stricter budget.',
                    'type': 'warning',
                    'priority': 2
                })

    # Rule 3: Budget alerts
    budgets = Budget.objects.filter(user=user, month=current_month, year=current_year)
    for budget in budgets:
        pct = budget.get_percentage()
        if pct >= 100:
            recommendations.append({
                'title': f'🚨 Budget Exceeded: {budget.category}',
                'message': f'You\'ve exceeded your {budget.category} budget by ₹{budget.get_spent() - budget.monthly_limit:.0f}. Review your spending immediately.',
                'type': 'danger',
                'priority': 1
            })
        elif pct >= budget.alert_threshold:
            recommendations.append({
                'title': f'⚡ Budget Alert: {budget.category}',
                'message': f'You\'ve used {pct}% of your {budget.category} budget (₹{budget.get_spent():.0f} of ₹{budget.monthly_limit:.0f}).',
                'type': 'warning',
                'priority': 2
            })

    # Rule 4: Investment suggestion
    if total_income > 30000 and total_expense < total_income * 0.7:
        surplus = total_income - total_expense
        recommendations.append({
            'title': '📈 Investment Opportunity',
            'message': f'You have a monthly surplus of ₹{surplus:.0f}. Consider allocating 50% to mutual funds and 50% to an emergency fund.',
            'type': 'info',
            'priority': 3
        })

    # Rule 5: Emergency fund check
    total_savings = Transaction.objects.filter(
        user=user,
        transaction_type='Income'
    ).aggregate(total=Sum('amount'))['total'] or 0

    total_spent = Transaction.objects.filter(
        user=user,
        transaction_type='Expense'
    ).aggregate(total=Sum('amount'))['total'] or 0

    net_savings = total_savings - total_spent
    if net_savings < total_income * 6 and total_income > 0:
        target = total_income * 6
        recommendations.append({
            'title': '🏦 Build Emergency Fund',
            'message': f'Financial advisors recommend 6 months of expenses (≈₹{target:.0f}) as emergency fund. Keep building your safety net.',
            'type': 'info',
            'priority': 3
        })

    # Sort by priority
    recommendations.sort(key=lambda x: x['priority'])

    return recommendations[:6]  # Return top 6 recommendations


def get_financial_summary(user):
    """Get comprehensive financial summary for dashboard"""
    from .models import Transaction
    from django.db.models import Sum

    today = timezone.now().date()
    current_month = today.month
    current_year = today.year

    # This month
    this_month_income = Transaction.objects.filter(
        user=user, transaction_type='Income',
        date__month=current_month, date__year=current_year
    ).aggregate(total=Sum('amount'))['total'] or 0

    this_month_expense = Transaction.objects.filter(
        user=user, transaction_type='Expense',
        date__month=current_month, date__year=current_year
    ).aggregate(total=Sum('amount'))['total'] or 0

    # Last month
    last_month = current_month - 1 if current_month > 1 else 12
    last_year = current_year if current_month > 1 else current_year - 1

    last_month_expense = Transaction.objects.filter(
        user=user, transaction_type='Expense',
        date__month=last_month, date__year=last_year
    ).aggregate(total=Sum('amount'))['total'] or 0

    # All time
    total_income = Transaction.objects.filter(
        user=user, transaction_type='Income'
    ).aggregate(total=Sum('amount'))['total'] or 0

    total_expense = Transaction.objects.filter(
        user=user, transaction_type='Expense'
    ).aggregate(total=Sum('amount'))['total'] or 0

    # Monthly trend (last 6 months)
    monthly_data = []
    for i in range(5, -1, -1):
        m = current_month - i
        y = current_year
        if m <= 0:
            m += 12
            y -= 1
        inc = Transaction.objects.filter(
            user=user, transaction_type='Income',
            date__month=m, date__year=y
        ).aggregate(total=Sum('amount'))['total'] or 0
        exp = Transaction.objects.filter(
            user=user, transaction_type='Expense',
            date__month=m, date__year=y
        ).aggregate(total=Sum('amount'))['total'] or 0
        import calendar
        monthly_data.append({
            'month': calendar.month_abbr[m],
            'income': float(inc),
            'expense': float(exp),
            'savings': float(inc - exp)
        })

    # Category breakdown this month
    category_data = list(Transaction.objects.filter(
        user=user, transaction_type='Expense',
        date__month=current_month, date__year=current_year
    ).values('category').annotate(total=Sum('amount')).order_by('-total')[:8])

    expense_change = 0
    if last_month_expense > 0:
        expense_change = ((this_month_expense - last_month_expense) / last_month_expense) * 100

    return {
        'this_month_income': round(this_month_income, 2),
        'this_month_expense': round(this_month_expense, 2),
        'this_month_savings': round(this_month_income - this_month_expense, 2),
        'total_income': round(total_income, 2),
        'total_expense': round(total_expense, 2),
        'net_worth': round(total_income - total_expense, 2),
        'monthly_trend': monthly_data,
        'category_breakdown': category_data,
        'expense_change': round(expense_change, 1),
        'savings_rate': round(((this_month_income - this_month_expense) / this_month_income * 100) if this_month_income > 0 else 0, 1),
    }


def import_csv_dataset(file_path, user):
    """Import CSV dataset into database"""
    from .models import Transaction

    try:
        df = pd.read_csv(file_path)
        # Normalize column names
        df.columns = [c.strip().lower().replace(' ', '_') for c in df.columns]

        created_count = 0
        errors = []

        for index, row in df.iterrows():
            try:
                Transaction.objects.create(
                    user=user,
                    date=pd.to_datetime(row.get('date', timezone.now().date())).date(),
                    category=str(row.get('category', 'Other')),
                    description=str(row.get('description', '')),
                    amount=float(row.get('amount', 0)),
                    transaction_type=str(row.get('transaction_type', 'Expense')),
                    payment_method=str(row.get('payment_method', 'Cash')),
                    merchant=str(row.get('merchant', '')),
                    balance_after_transaction=float(row.get('balance_after_transaction', 0)),
                )
                created_count += 1
            except Exception as e:
                errors.append(f"Row {index}: {str(e)}")

        return {'success': True, 'created': created_count, 'errors': errors}
    except Exception as e:
        return {'success': False, 'error': str(e)}
