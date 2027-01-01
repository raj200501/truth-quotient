"""Numbers of invoices, and places in lists and trees (from PyPI), on a real PostgreSQL server, under TLC, as check_sql.py has it: do two rows that are made at the same time get the same number?

  python docs/debt/check_numbers.py FOLDER HOST PORT USER DBNAME [NAME...]      needs $TQ_TLA_JAR

FOLDER has django-invoicing, django-autosequence, django-treebeard and what they need (num/needs) (in num/), django-sequences, django-ordered-model and Django 5.2 (in plans/), and psycopg (ob/needs), unpacked."""
import datetime
import glob
import logging
import os
import sys
import warnings

from check_sql import Case, judge


def cases():
    import sequences
    from autosequence.fields import AutoSequenceField
    from django.db import connection, models, transaction
    from invoicing.models import Invoice
    from ordered_model.models import OrderedModel
    from treebeard.mp_tree import MP_Node

    class Numbered(models.Model):
        number = models.IntegerField()

        class Meta:
            app_label, db_table = "sites", "shop_numbered"

    class Item(OrderedModel):
        class Meta(OrderedModel.Meta):
            app_label, db_table = "sites", "shop_item"

    class Ticket(models.Model):
        shop = models.IntegerField()
        number = AutoSequenceField(unique_with="shop")

        class Meta:
            app_label, db_table = "sites", "shop_ticket"

    class Node(MP_Node):
        class Meta:
            app_label, db_table = "sites", "shop_node"
    there = connection.introspection.table_names()
    for model in (Numbered, Item, Ticket, Node):
        with connection.schema_editor() as editor:
            if model._meta.db_table in there:
                editor.delete_model(model)
            editor.create_model(model)
    rules = ("Apart", "Calm", "Locks")

    def see(model, field):
        def look(errors):
            values = list(model.objects.values_list(field, flat=True))
            return len(values), len(set(values)), sum(e is not None for e in errors)
        return look

    def empty(model, more=lambda: None):
        def reset():
            model.objects.all().delete()
            more()
        return reset

    def whole(do):
        def work():
            with transaction.atomic():
                do()
        return work
    for first in (True, False):
        def begin(first=first):
            sequences.delete("invoices")
            if not first:
                Numbered.objects.create(number=sequences.get_next_value("invoices"))
        yield Case(f"django-sequences, {'the first two' if first else 'two more'}", ("sequences_sequence", "shop_numbered"), empty(Numbered, begin),
                   [whole(lambda: Numbered.objects.create(number=sequences.get_next_value("invoices")))] * 2, see(Numbered, "number"), rules)
    today = datetime.date.today()

    def invoice():
        Invoice.objects.create(type="INVOICE", date_issue=today, date_tax_point=today, date_due=today, currency="EUR", payment_method="BANK_TRANSFER", customer_name="c", customer_country="SK", supplier_name="s", supplier_country="SK", bank_iban="SK3112000000198742637541")
    tables = ("invoicing_invoice",)
    yield Case("django-invoicing, two invoices that are saved by themselves", tables, empty(Invoice), [invoice] * 2, see(Invoice, "sequence"), rules)
    yield Case("django-invoicing, each in a transaction of the program", tables, empty(Invoice), [whole(invoice)] * 2, see(Invoice, "sequence"), rules)
    yield Case("django-ordered-model, two items", ("shop_item",), empty(Item), [whole(lambda: Item.objects.create())] * 2, see(Item, "order"), rules)
    yield Case("django-autosequence, two tickets of one shop", ("shop_ticket",), empty(Ticket), [whole(lambda: Ticket.objects.create(shop=1))] * 2, see(Ticket, "number"), rules)
    yield Case("django-treebeard, two roots", ("shop_node",), empty(Node), [lambda: Node.objects.add_root({})] * 2, see(Node, "path"), rules)
    root = []

    def planted():
        root[:] = [Node.objects.add_root({}).pk]
    yield Case("django-treebeard, two children of one node", ("shop_node",), empty(Node, planted), [lambda: Node.objects.add_child(Node.objects.get(pk=root[0]), {})] * 2, see(Node, "path"), rules)


def main():
    folder, host, port, user, name = sys.argv[1:6]
    folder = os.path.abspath(folder)
    for package in ("num/needs", "num/django-model-utils", "ob/needs", "plans", *(os.path.relpath(p, folder) for p in glob.glob(os.path.join(folder, "num/django-invoicing/django_invoicing-*"))), "num/django-autosequence", "num/django-treebeard"):
        sys.path.insert(0, os.path.join(folder, package))
    from django.conf import settings
    settings.configure(USE_TZ=True, SECRET_KEY="x", DEFAULT_AUTO_FIELD="django.db.models.AutoField", TEMPLATES=[{"BACKEND": "django.template.backends.django.DjangoTemplates"}],
                       INSTALLED_APPS=["django.contrib.contenttypes", "django.contrib.auth", "django.contrib.sites", "sequences", "ordered_model", "treebeard", "invoicing"],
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
