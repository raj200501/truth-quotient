"""Payments, subscriptions and points (from PyPI) on a real PostgreSQL server, under TLC, as check_sql.py has it: is money given back twice, or something lost, if two things are done at the same time?

  python docs/debt/check_money.py FOLDER HOST PORT USER DBNAME [NAME...]      needs $TQ_TLA_JAR

FOLDER has django-payments, django-plans and what they need (in plans/), pinax-points (st/) and psycopg (ob/needs), unpacked.  The payments are those of the dummy provider of django-payments, which stands for a bank that gives back what it is told to."""
import datetime
import logging
import os
import sys
import warnings

from check_sql import Case, judge


def cases():
    from django.contrib.auth.models import User
    from django.db import connection
    from payments import PaymentStatus
    from payments.dummy import DummyProvider
    from payments.models import BasePayment
    from plans.models import Order, Plan, Pricing, UserPlan
    from pinax.points.models import AwardedPointValue, TargetStat, award_points
    rules, bank = ("Enough", "Adds", "Locks"), []

    class Payment(BasePayment):
        class Meta:
            app_label = "sites"
            db_table = "shop_payment"
    with connection.schema_editor() as editor:
        if "shop_payment" in connection.introspection.table_names():
            editor.delete_model(Payment)
        editor.create_model(Payment)
    give = DummyProvider.refund

    def refund(self, payment, amount=None):
        bank.append(int(amount))
        return give(self, payment, amount)
    DummyProvider.refund = refund

    def paid():
        bank.clear()
        Payment.objects.all().delete()
        Payment.objects.create(pk=1, variant="default", status=PaymentStatus.CONFIRMED, currency="EUR", total=10, captured_amount=10, token="x")
    for amount in (10, 5):
        yield Case(f"django-payments: {amount} of a payment of 10 is refunded twice at the same time", ("shop_payment",), paid, [lambda amount=amount: Payment.objects.get(pk=1).refund(amount)] * 2,
                   lambda e: (10, int(Payment.objects.get(pk=1).captured_amount), sum(bank)), rules)

    user, _ = User.objects.get_or_create(username="u", defaults={"email": "u@example.com"})
    plan, _ = Plan.objects.get_or_create(name="p", defaults={"available": True, "created": datetime.date.today()})
    month, _ = Pricing.objects.get_or_create(name="30 days", defaults={"period": 30})
    plan.planpricing_set.get_or_create(pricing=month, defaults={"price": 10})
    today = datetime.date.today()
    orders = []

    def subscribed(number, done):
        def reset():
            Order.objects.all().delete()
            UserPlan.objects.all().delete()
            UserPlan.objects.create(user=user, plan=plan, expire=today + datetime.timedelta(days=100), active=True)
            orders[:] = []
            for _ in range(number):
                order = Order.objects.create(user=User.objects.get(pk=user.pk), plan=plan, pricing=month, amount=10, currency="EUR")
                if done:
                    order.complete_order()
                orders.append(order.pk)
        return reset
    days = lambda: (UserPlan.objects.get(user=user).expire - today).days   # noqa: E731
    does = lambda i, what: lambda: getattr(Order.objects.get(pk=orders[i]), what)()   # noqa: E731
    tables = ("plans_order", "plans_userplan")
    yield Case("django-plans: one order of 30 days is completed twice at the same time, 130 is right", tables, subscribed(1, False), [does(0, "complete_order")] * 2, lambda e: (130, days(), 0), rules)
    yield Case("django-plans: two orders of 30 days are completed at the same time, 160 is right", ("FOR UPDATE", "UPDATE"), subscribed(2, False), [does(0, "complete_order"), does(1, "complete_order")], lambda e: (160, days(), 0), rules)
    yield Case("django-plans: one order of 30 days is returned twice at the same time, 100 is right", ("FOR UPDATE", "UPDATE"), subscribed(1, True), [does(0, "return_order")] * 2, lambda e: (100, days(), 0), rules)

    def points():
        AwardedPointValue.objects.all().delete()
        TargetStat.objects.all().delete()
        award_points(user, 10)
    yield Case("pinax-points: two spend 10 points, with 10 there and no totals below 0", ('FROM "auth_user"', 'points_awardedpointvalue" ('), points, [lambda: award_points(User.objects.get(pk=user.pk), -10)] * 2,
               lambda e: (10, TargetStat.objects.get(target_user=user).points, -sum(a.points for a in AwardedPointValue.objects.filter(points__lt=0))), rules)


def main():
    folder, host, port, user, name = sys.argv[1:6]
    for package in ("ob/needs", "st/pinax-points", "plans"):
        sys.path.insert(0, os.path.join(os.path.abspath(folder), package))
    from django.conf import settings
    settings.configure(USE_TZ=True, SECRET_KEY="x", DEFAULT_AUTO_FIELD="django.db.models.AutoField", PAYMENT_VARIANTS={"default": ("payments.dummy.DummyProvider", {})}, PAYMENT_HOST="localhost", PAYMENT_MODEL="sites.Payment",
                       PINAX_POINTS_ALLOW_NEGATIVE_TOTALS=False, PLANS_CURRENCY="EUR", PLANS_SEND_EMAILS_PLAN_EXTENDED=False, PLANS_SEND_EMAILS_PLAN_CHANGED=False, SEND_PLANS_EMAILS=False,
                       INSTALLED_APPS=["django.contrib.contenttypes", "django.contrib.auth", "django.contrib.sites", "ordered_model", "sequences", "payments", "plans", "pinax.points"],
                       DATABASES={"default": {"ENGINE": "django.db.backends.postgresql", "HOST": host, "PORT": port, "USER": user, "NAME": name, "OPTIONS": {"options": "-c deadlock_timeout=60s"}}})
    import django
    import psycopg
    from django.dispatch import Signal
    from django.utils import translation
    translation.ugettext_lazy = translation.gettext_lazy   # pinax-points is from before Django 4, which took these two away
    begin = Signal.__init__
    Signal.__init__ = lambda self, providing_args=None, use_caching=False: begin(self, use_caching)
    logging.disable(logging.CRITICAL)
    warnings.simplefilter("ignore")
    django.setup()
    from django.core.management import call_command
    call_command("migrate", verbosity=0)
    return judge(cases(), psycopg.connect(host=host, port=port, user=user, dbname=name, autocommit=True), sys.argv[6:])


if __name__ == "__main__":
    sys.exit(main())
