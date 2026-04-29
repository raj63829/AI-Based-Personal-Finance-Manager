"""
Management command to seed the database with demo data
Usage: python manage.py seed_demo
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from finance.models import Transaction, Budget, SavingsGoal, UserProfile
from finance.ml_model import import_csv_dataset
from django.utils import timezone
import os


class Command(BaseCommand):
    help = 'Seeds the database with demo data for testing'

    def add_arguments(self, parser):
        parser.add_argument('--csv', type=str, help='Path to CSV file', default=None)
        parser.add_argument('--username', type=str, default='demo')
        parser.add_argument('--password', type=str, default='demo@1234')

    def handle(self, *args, **options):
        username = options['username']
        password = options['password']

        # Create or get demo user
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                'email': 'demo@financeai.com',
                'first_name': 'Demo',
                'last_name': 'User',
            }
        )
        if created:
            user.set_password(password)
            user.save()
            UserProfile.objects.create(user=user, monthly_budget=75000)
            self.stdout.write(self.style.SUCCESS(f'Created user: {username} / {password}'))
        else:
            self.stdout.write(f'Using existing user: {username}')

        # Import CSV if provided
        csv_path = options.get('csv')
        if not csv_path:
            # Try default path
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
            csv_path = os.path.join(base_dir, 'dataset', 'ai_personal_finance_dataset.csv')

        if os.path.exists(csv_path):
            # Clear existing transactions for demo user
            Transaction.objects.filter(user=user).delete()
            result = import_csv_dataset(csv_path, user)
            if result['success']:
                self.stdout.write(self.style.SUCCESS(f"Imported {result['created']} transactions"))
            else:
                self.stdout.write(self.style.ERROR(f"Import failed: {result.get('error')}"))
        else:
            self.stdout.write(self.style.WARNING(f'CSV not found: {csv_path}'))

        # Create sample budgets
        today = timezone.now().date()
        Budget.objects.get_or_create(
            user=user, category='Food & Dining', month=today.month, year=today.year,
            defaults={'monthly_limit': 8000, 'alert_threshold': 80}
        )
        Budget.objects.get_or_create(
            user=user, category='Transport', month=today.month, year=today.year,
            defaults={'monthly_limit': 5000, 'alert_threshold': 80}
        )
        Budget.objects.get_or_create(
            user=user, category='Shopping', month=today.month, year=today.year,
            defaults={'monthly_limit': 10000, 'alert_threshold': 75}
        )
        Budget.objects.get_or_create(
            user=user, category='Entertainment', month=today.month, year=today.year,
            defaults={'monthly_limit': 3000, 'alert_threshold': 80}
        )
        self.stdout.write(self.style.SUCCESS('Created sample budgets'))

        # Create savings goals
        from datetime import date
        SavingsGoal.objects.get_or_create(
            user=user, name='Emergency Fund',
            defaults={
                'target_amount': 300000,
                'current_amount': 125000,
                'target_date': date(2025, 12, 31),
                'color': '#10b981'
            }
        )
        SavingsGoal.objects.get_or_create(
            user=user, name='New Laptop',
            defaults={
                'target_amount': 120000,
                'current_amount': 45000,
                'target_date': date(2025, 6, 30),
                'color': '#3b82f6'
            }
        )
        SavingsGoal.objects.get_or_create(
            user=user, name='Vacation Trip',
            defaults={
                'target_amount': 80000,
                'current_amount': 20000,
                'target_date': date(2025, 4, 1),
                'color': '#f59e0b'
            }
        )
        self.stdout.write(self.style.SUCCESS('Created savings goals'))

        self.stdout.write(self.style.SUCCESS(
            f'\n✅ Demo setup complete!\n'
            f'   URL: http://127.0.0.1:8000/login/\n'
            f'   Username: {username}\n'
            f'   Password: {password}\n'
            f'   Admin: http://127.0.0.1:8000/admin/\n'
        ))
