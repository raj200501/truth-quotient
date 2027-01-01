"""Votes, ratings, coupons and codes that are for one use (from PyPI), on a real PostgreSQL server, under TLC, as check_sql.py has it: does each count once, if two come at the same time?

  python docs/debt/check_once.py FOLDER HOST PORT USER DBNAME [NAME...]      needs $TQ_TLA_JAR

FOLDER has django-vote, django-star-ratings, django-simple-coupons, django-magiclink and django-otp (in vote/), django-model-utils (num/), Django 5.2, swapper and what else they need (plans/), and psycopg (ob/needs), unpacked."""
import datetime
import logging
import os
import sys
import time
import warnings

from check_sql import Case, judge


def cases():
    from django.contrib.auth.models import User
    from django.db import connection, models, transaction
    from django.utils import timezone
    from django_otp import match_token
    from django_otp.oath import TOTP
    from django_otp.plugins.otp_static.models import StaticDevice
    from django_otp.plugins.otp_totp import models as totp
    from django_simple_coupons.models import AllowedUsersRule, Coupon, Discount, MaxUsesRule, Ruleset, ValidityRule
    from django_simple_coupons.validations import validate_coupon
    from magiclink.models import MagicLink
    from star_ratings.models import Rating, UserRating
    from vote.models import Vote, VoteModel

    class Post(VoteModel):
        text = models.TextField(default="")

        class Meta:
            app_label, db_table = "sites", "shop_post"
    with connection.schema_editor() as editor:
        if "shop_post" in connection.introspection.table_names():
            editor.delete_model(Post)
        editor.create_model(Post)
    one, two = (User.objects.get_or_create(username=n)[0] for n in ("one", "two"))
    rules, said = ("Enough", "Counts", "Locks"), []

    def says(do):   # whether it was accepted
        def work():
            said.append(bool(do()))
        return work

    def whole(do):
        def work():
            with transaction.atomic():
                return do()
        return work

    def posted():
        said.clear()
        Vote.objects.all().delete()
        Post.objects.all().delete()
        Post.objects.create(pk=1)
    up = lambda user: says(lambda: Post.objects.get(pk=1).votes.up(user.pk))   # noqa: E731
    ups = lambda e: Post.objects.get(pk=1).num_vote_up   # noqa: E731
    yield Case("django-vote, one votes twice", ("shop_post", "vote_vote"), posted, [up(one)] * 2, lambda e: (1, ups(e), sum(said)), rules)
    yield Case("django-vote, two vote", ("FOR UPDATE", "UPDATE", "INSERT"), posted, [up(one), up(two)], lambda e: (2, ups(e), sum(said)), rules)

    def rated():
        UserRating.objects.all().delete()
        Rating.objects.all().delete()
        posted()
        Rating.objects.for_instance(Post.objects.get(pk=1))
    rate = lambda user: lambda: Rating.objects.rate(Post.objects.get(pk=1), 5, user=user)   # noqa: E731
    tables = ('FROM "star_ratings_userrating"', 'INSERT INTO "star_ratings_userrating"', 'UPDATE "star_ratings_rating"')
    yield Case("django-star-ratings, two rate", tables, rated, [rate(one), rate(two)], lambda e: (2, Rating.objects.get().count, UserRating.objects.count()), rules)

    def offered():
        said.clear()
        Coupon.objects.all().delete()
        later = timezone.now() + datetime.timedelta(days=1)
        ruleset = Ruleset.objects.create(allowed_users=AllowedUsersRule.objects.create(all_users=True), max_uses=MaxUsesRule.objects.create(max_uses=1, uses_per_user=1), validity=ValidityRule.objects.create(expiration_date=later, is_active=True))
        Coupon.objects.create(code="ONE", discount=Discount.objects.create(value=10), ruleset=ruleset)

    def redeem(user):   # as its README does
        if not validate_coupon(coupon_code="ONE", user=user)["valid"]:
            return False
        Coupon.objects.get(code="ONE").use_coupon(user=user)
        return True
    yield Case("django-simple-coupons, two use a coupon that is for one use", ('FROM "django_simple_coupons_coupon"', 'UPDATE "django_simple_coupons_coupon"'), offered,
               [says(whole(lambda: redeem(one))), says(whole(lambda: redeem(two)))], lambda e: (1, Coupon.objects.get().times_used, sum(said)), rules)

    def linked():
        said.clear()
        MagicLink.objects.all().delete()
        MagicLink.objects.create(pk=1, email="a@example.com", token="t", expiry=timezone.now() + datetime.timedelta(days=1))
    yield Case("django-magiclink, one link is used twice", ("magiclink_magiclink",), linked, [says(whole(lambda: not (m := MagicLink.objects.get(pk=1)).disabled and m.used()))] * 2, lambda e: (1, MagicLink.objects.get().times_used, sum(said)), rules)

    def coded():
        said.clear()
        StaticDevice.objects.all().delete()
        StaticDevice.objects.create(user=one, name="d").token_set.create(token="code")
    yield Case("django-otp, one static code is used twice", ("otp_static",), coded, [says(lambda: match_token(one, "code"))] * 2, lambda e: (1, 1 - StaticDevice.objects.get().token_set.count(), sum(said)), rules)
    now = time.time()
    totp.time = type("T", (), {"time": staticmethod(lambda: now)})
    token = []

    def timed():
        said.clear()
        StaticDevice.objects.all().delete()
        totp.TOTPDevice.objects.all().delete()
        device = totp.TOTPDevice.objects.create(user=one, name="t")
        generator = TOTP(device.bin_key)
        generator.time = now
        token[:] = [generator.token()]
    yield Case("django-otp, one code of an app is used twice", ("otp_totp",), timed, [says(lambda: match_token(one, token[0]))] * 2, lambda e: (1, int(totp.TOTPDevice.objects.get().last_t > 0), sum(said)), rules)


def main():
    folder, host, port, user, name = sys.argv[1:6]
    folder = os.path.abspath(folder)
    for package in ("num/django-model-utils", "ob/needs", "plans", "vote/django-vote", "vote/django-star-ratings", "vote/django-simple-coupons", "vote/django-magiclink", "vote/django-otp"):
        sys.path.insert(0, os.path.join(folder, package))
    from django.conf import settings
    settings.configure(USE_TZ=True, SECRET_KEY="x", DEFAULT_AUTO_FIELD="django.db.models.AutoField", LOGIN_REDIRECT_URL="/",
                       INSTALLED_APPS=["django.contrib.contenttypes", "django.contrib.auth", "django.contrib.sites", "vote", "star_ratings", "django_simple_coupons", "magiclink", "django_otp", "django_otp.plugins.otp_static", "django_otp.plugins.otp_totp"],
                       DATABASES={"default": {"ENGINE": "django.db.backends.postgresql", "HOST": host, "PORT": port, "USER": user, "NAME": name, "OPTIONS": {"options": "-c deadlock_timeout=60s"}}})
    import django
    import psycopg
    logging.disable(logging.CRITICAL)
    warnings.simplefilter("ignore")
    django.setup()
    from django.core.management import call_command
    call_command("migrate", verbosity=0)
    return judge(cases(), psycopg.connect(host=host, port=port, user=user, dbname=name, autocommit=True), sys.argv[6:])


if __name__ == "__main__":
    sys.exit(main())
