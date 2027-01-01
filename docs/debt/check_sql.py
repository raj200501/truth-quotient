"""Shops and wallets (from PyPI) on a real PostgreSQL server, under TLC: can two customers get the last one, or money be lost, if two transactions overlap?

  python docs/debt/check_sql.py FOLDER HOST PORT USER DBNAME [NAME...]      needs $TQ_TLA_JAR

FOLDER has dj-wallet and django-shop (in st/), django-oscar and what it needs (in oscar/), psycopg (ob/needs), and Django 4.2 (django42), unpacked.  Two transactions are run by the library's own code, each on a connection of its own, and stop before each statement that touches the tables in question (for the two refunds, that locks a row; for django-oscar, before it looks whether the product is there, and before it takes it), and before COMMIT.  Every order of these is tried, by doing it all again from the same content,
so it is PostgreSQL itself that says what each one sees, and who has to wait.  The orders, and what came of them, are the tree that TLC goes through; it has to find as many places in it as there are here.  The rules:
  Enough   never is more given away than there was
  Adds     what is stored is what there was, less what was given away
  Locks    the two never wait for each other
  Apart    (for check_numbers.py, where it is how many rows, how many different numbers, and how many errors) no number is there twice
  Calm     neither of the two ends with an error
  Counts   (for check_once.py) what is stored as the number of them is how many were accepted"""
import logging
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import types
import warnings


class Turn:
    """A transaction in a thread, which goes on until its next stop when it is let"""
    def __init__(self, do, tables):
        self.do, self.tables = do, tables
        self.go, self.rests, self.at, self.ended, self.error, self.pid, self.drop = threading.Semaphore(0), threading.Event(), None, False, None, None, False
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()
        self.rests.wait()

    def stop(self, what):
        self.at = what
        self.rests.set()
        self.go.acquire()
        if self.drop:
            raise RuntimeError("nobody looks at the rest")

    def run(self):
        from django.db import connection
        connection.ensure_connection()
        self.pid = connection.connection.info.backend_pid
        commit = connection._commit

        def watched():
            self.stop("COMMIT")
            return commit()

        def wrapper(execute, sql, params, many, context):
            if any(t in sql for t in self.tables) and not sql.startswith(("SAVEPOINT", "RELEASE")):
                self.stop(re.sub(r"SELECT .*? FROM", "SELECT .. FROM", re.sub(r'"[a-z_]+"\.', "", sql).replace('"', "")))
            return execute(sql, params, many, context)
        connection._commit = watched
        try:
            with connection.execute_wrapper(wrapper):
                self.do()
        except Exception as error:
            self.error = f"{type(error).__name__}: {error}"
        finally:
            connection.close()
            self.ended, self.at = True, None
            self.rests.set()


class Case:
    def __init__(self, name, tables, reset, both, see, rules):
        self.name, self.tables, self.reset, self.both, self.see, self.rules = name, tables, reset, both, see, rules


def play(case, order, monitor):
    """Does the steps in this order, and then says: (who can go on, what each is about to do, who waits, what came of it if both ended)"""
    case.reset()
    turns, waits, said = [Turn(do, case.tables) for do in case.both], set(), []

    def settle(i):
        """Until it stops, ends, or waits for a lock"""
        t, begun = turns[i], time.time()
        while not t.rests.wait(0.004):
            kind = monitor.execute("SELECT wait_event_type FROM pg_stat_activity WHERE pid = %s", (t.pid,)).fetchone()
            if kind and kind[0] == "Lock" and time.time() - begun > 0.012:
                waits.add(i)
                return
            assert time.time() - begun < 20, "it hangs"
        waits.discard(i)
    for i in order:
        said.append(turns[i].at)
        turns[i].rests.clear()
        turns[i].go.release()
        settle(i)
        for other in list(waits - {i}):   # does it go on now?
            time.sleep(0.004)
            settle(other)
    can = [i for i in (0, 1) if not turns[i].ended and i not in waits]
    dead = len(waits) == 2 or len(waits) == 1 and not can
    result = None
    if not can and not dead:
        result = [t.error for t in turns]
    for t in turns:
        t.drop = True
    for i in waits:
        monitor.execute("SELECT pg_cancel_backend(%s)", (turns[i].pid,))
    for t in turns:
        for _ in range(20):
            t.go.release()   # it may stop a few times more on its way out
        t.thread.join()
    return can, dead, None if result is None else case.see(result), said


def explore(case, monitor):
    nodes, todo = {}, [()]
    while todo:
        order = todo.pop()
        nodes[order] = play(case, order, monitor)
        todo += [(*order, i) for i in nodes[order][0]]
    return nodes


def tlc(nodes, rules):
    number = {o: i + 1 for i, o in enumerate(sorted(nodes, key=lambda o: (len(o), o)))}
    rows = sorted(nodes, key=number.get)
    text = f"""---- MODULE Overlap ----
(* Written by check_sql.py: Goes[n] is who can go on at n, and where that leads; Ends[n] is what came of it: <<there was, stored, given away>>. *)
EXTENDS Integers, TLC
Goes == <<{', '.join('{' + ', '.join(f'<<{i + 1}, {number[(*o, i)]}>>' for i in nodes[o][0]) + '}' for o in rows)}>>
Ends == {' @@ '.join(f'{number[o]} :> <<{", ".join(map(str, nodes[o][2]))}>>' for o in rows if nodes[o][2]) or '<<>>'}
Waits == {{{', '.join(str(number[o]) for o in rows if nodes[o][1])}}}
VARIABLE at
Init == at = 1
Next == \\E g \\in Goes[at] : at' = g[2]
Spec == Init /\\ [][Next]_at
Enough == at \\in DOMAIN Ends => Ends[at][3] <= Ends[at][1]
Adds == at \\in DOMAIN Ends => Ends[at][2] = Ends[at][1] - Ends[at][3]
Locks == at \\notin Waits
Apart == at \\in DOMAIN Ends => Ends[at][2] = Ends[at][1]
Counts == at \\in DOMAIN Ends => Ends[at][2] = Ends[at][3]
Calm == at \\in DOMAIN Ends => Ends[at][3] = 0
====
"""
    with tempfile.TemporaryDirectory() as folder:
        for name, lines in (("Overlap.tla", text), ("Overlap.cfg", "SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\n" + "".join(f"INVARIANT {r}\n" for r in rules))):
            with open(os.path.join(folder, name), "w") as f:
                f.write(lines)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-Xss64m", "-cp", os.path.abspath(os.environ["TQ_TLA_JAR"]), "tlc2.TLC", "-workers", "2", "Overlap.tla"], cwd=folder, capture_output=True, text=True)
    broken = re.search(r"Invariant (\w+) is violated", run.stdout)
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:])
    return int(re.findall(r"([\d,]+) distinct states found", run.stdout)[-1].replace(",", "")), broken and broken[1]


def breaks(node):
    _, dead, ends, _ = node
    bad = {"Locks"} if dead else set()
    if ends:
        was, stored, given = ends
        bad |= ({"Enough"} if given > was else set()) | ({"Adds"} if stored != was - given else set()) | ({"Apart"} if stored != was else set()) | ({"Calm"} if given else set()) | ({"Counts"} if stored != given else set())
    return bad


def judge(cases, monitor, only=()):
    """Tries every case, and says what holds; true if TLC and the search here disagree"""
    wrong = 0
    for case in cases:
        if only and not any(case.name.startswith(o) for o in only):
            continue
        nodes = explore(case, monitor)
        found = {}
        for order in sorted(nodes, key=lambda o: (len(o), o)):
            for rule in breaks(nodes[order]):
                found.setdefault(rule, order)
        found = {r: found[r] for r in case.rules if r in found}
        there, broken = tlc(nodes, [r for r in case.rules if r not in found])
        if broken or there != len(nodes) or any(tlc(nodes, [r])[1] != r for r in found):
            wrong += 1
            print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {len(nodes)} states")
        orders = sum(not n[0] for n in nodes.values())
        if "Counts" in case.rules and any(n[2][2] == 0 for n in nodes.values() if n[2]):
            raise RuntimeError(f"{case.name}: none was accepted, so it is the check that is wrong")
        if "Calm" in case.rules and all(n[2][2] == 2 for n in nodes.values() if n[2]):
            raise RuntimeError(f"{case.name}: both end with an error each time, so it is the check that is wrong")
        if orders < 6:   # each has to stop twice at least, or nothing overlaps
            raise RuntimeError(f"{case.name}: only {orders} orders, so they never stopped where it matters")
        print(f"{'FAILS' if found else 'holds'}  {case.name}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in case.rules) + f" ({orders:,} orders, {len(nodes):,} states)")
        for rule, order in found.items():
            _, dead, ends, said = nodes[order]
            print(f"       {rule}: " + ("the two wait for each other" if dead else ("{} rows with {} different numbers, and {} errors" if "Apart" in case.rules else "{} may be accepted, {} is stored as their number, and {} were accepted" if "Counts" in case.rules else "there was {}, {} is stored, and {} given away").format(*ends)))
            for i, step in zip(order, said):
                print(f"         {i + 1}: {step[:110]}{'..' if len(step) > 110 else ''}")
        sys.stdout.flush()
    return bool(wrong)


def cases(folder):
    from django.contrib.auth.models import User
    from django.contrib.contenttypes.models import ContentType
    from django.db import connection
    from dj_wallet.models import Transaction, Transfer, Wallet
    from dj_wallet.services.common import WalletService
    from dj_wallet.services.transfer import TransferService
    kind = ContentType.objects.get_for_model(User)
    Wallet.objects.all().delete()
    first, second = (Wallet.objects.create(holder_type=kind, holder_id=i, slug="default") for i in (1, 2))

    def wallets(a, b, more=lambda: None):
        def reset():
            Transfer.objects.all().delete()
            Transaction.objects.all().delete()
            Wallet.objects.filter(pk=first.pk).update(balance=a)
            Wallet.objects.filter(pk=second.pk).update(balance=b)
            more()
        return reset
    balance = lambda w: int(Wallet.objects.get(pk=w.pk).balance)   # noqa: E731
    holders = [types.SimpleNamespace(wallet=w) for w in (first, second)]
    both = ("Enough", "Adds", "Locks")
    yield Case("dj-wallet: two withdraw 10 from a wallet with 10", ("dj_wallet",), wallets(10, 0), [lambda: WalletService.withdraw(first, 10)] * 2, lambda e: (10, balance(first), 10 * e.count(None)), both)
    made = []

    def pending():
        made[:] = [WalletService.withdraw(first, 10, confirmed=False)]
    yield Case("dj-wallet: one pending withdrawal of 10 is confirmed twice, with 30 there", ("dj_wallet",), wallets(30, 0, pending), [lambda: WalletService.confirm_transaction(made[0])] * 2, lambda e: (10, balance(first) - 20, 30 - balance(first)), both)
    sent = []

    def transfers():
        sent[:] = [TransferService.transfer(holders[0], holders[1], 5), TransferService.transfer(holders[1], holders[0], 5)]
    yield Case("dj-wallet: one transfer is refunded twice", ("dj_wallet_wallet", "dj_wallet_transfer"), wallets(20, 20, transfers), [lambda: TransferService.refund(sent[0])] * 2, lambda e: (5, balance(second) - 15, 20 - balance(second)), both)
    yield Case("dj-wallet: two transfers, one each way", ("dj_wallet_wallet",), wallets(20, 20), [lambda: TransferService.transfer(holders[0], holders[1], 5), lambda: TransferService.transfer(holders[1], holders[0], 5)],
               lambda e: (20, balance(first) + 5 * e[0:1].count(None) - 5 * e[1:].count(None), 0), both)
    yield Case("dj-wallet: two refunds, of transfers each way", ("FOR UPDATE",), wallets(20, 20, transfers), [lambda: TransferService.refund(sent[0]), lambda: TransferService.refund(sent[1])],
               lambda e: (20, balance(first) - 5 * e[0:1].count(None) + 5 * e[1:].count(None), 0), both)

    from oscar.core.loading import get_class, get_model
    from oscar.test import factories
    Order, Line, Stock = get_model("order", "Order"), get_model("order", "Line"), get_model("partner", "StockRecord")
    from django.contrib.sites.models import Site
    Site.objects.get_or_create(pk=1, defaults={"domain": "x", "name": "x"})
    product = factories.create_product(num_in_stock=1)
    stock = Stock.objects.get(product=product)
    OrderCreator, Selector, Free = get_class("order.utils", "OrderCreator"), get_class("partner.strategy", "Selector"), get_class("shipping.methods", "Free")
    Total = get_class("checkout.calculators", "OrderTotalCalculator")
    numbers, baskets = [0], []

    def shop():
        Line.objects.all().delete()
        Order.objects.all().delete()
        get_model("basket", "Basket").objects.all().delete()
        Stock.objects.filter(pk=stock.pk).update(num_in_stock=1, num_allocated=None)
        baskets[:] = []
        for _ in range(2):
            basket = factories.create_basket(empty=True)
            basket.add_product(product)
            baskets.append(basket.pk)

    def buy(i):
        numbers[0] += 1
        basket = get_model("basket", "Basket").objects.get(pk=baskets[i])
        basket.strategy = Selector().strategy()
        for line in basket.all_lines():   # as the checkout views do before the payment
            permitted, reason = line.purchase_info.availability.is_purchase_permitted(line.quantity)
            if not permitted:
                raise ValueError(reason)
        charge = Free().calculate(basket)
        OrderCreator().place_order(basket=basket, total=Total().calculate(basket, charge), shipping_method=Free(), shipping_charge=charge, order_number=f"{numbers[0]}-{i}")
    yield Case("django-oscar: two customers buy the last one", ('FROM "basket_basket"', 'UPDATE "partner_stockrecord"'), shop, [lambda: buy(0), lambda: buy(1)], lambda e: (1, 1 - (Stock.objects.get(pk=stock.pk).num_allocated or 0), e.count(None)), both)

    # django-shop: the function itself, on a model with the field that it asks for, as the package needs an old Django
    import ast
    with open(os.path.join(folder, "st", "django-shop", "shop", "models", "product.py")) as f:
        tree = ast.parse(f.read())
    mixin = next(c for c in tree.body if isinstance(c, ast.ClassDef) and c.name == "AvailableProductMixin")
    space = {"ProductNotAvailable": ValueError}
    exec(compile(ast.Module([f for f in mixin.body if getattr(f, "name", "") == "deduct_from_stock"], []), "product.py", "exec"), space)
    from django.db import models

    class Product(models.Model):
        quantity = models.IntegerField()
        deduct_from_stock = space["deduct_from_stock"]

        class Meta:
            app_label = "sites"
            db_table = "shop_product"
    with connection.schema_editor() as editor:
        if "shop_product" in connection.introspection.table_names():
            editor.delete_model(Product)
        editor.create_model(Product)
    for there in (1, 5):
        def stocked(there=there):
            Product.objects.all().delete()
            Product.objects.create(id=1, quantity=there)

        def order():
            from django.db import transaction
            with transaction.atomic():
                Product.objects.get(id=1).deduct_from_stock(1)
        yield Case(f"django-shop: two customers buy one each, with {there} there", ("shop_product",), stocked, [order] * 2, lambda e, there=there: (there, Product.objects.get(id=1).quantity, e.count(None)), both)


def main():
    folder, host, port, user, name = sys.argv[1:6]
    only = sys.argv[6:]
    for package in ("oscar", "ob/needs", "st/dj-wallet", "django42"):   # an old Django, for haystack, which comes first
        sys.path.insert(0, os.path.join(os.path.abspath(folder), package))
    import oscar
    import oscar.defaults
    from django.conf import settings
    settings.configure(**{k: getattr(oscar.defaults, k) for k in dir(oscar.defaults) if k.startswith("OSCAR")}, USE_TZ=True, SECRET_KEY="x", SITE_ID=1, DEFAULT_AUTO_FIELD="django.db.models.AutoField", ROOT_URLCONF="", HAYSTACK_CONNECTIONS={"default": {"ENGINE": "haystack.backends.simple_backend.SimpleEngine"}},
                       INSTALLED_APPS=[*oscar.INSTALLED_APPS, "dj_wallet"], DATABASES={"default": {"ENGINE": "django.db.backends.postgresql", "HOST": host, "PORT": port, "USER": user, "NAME": name, "OPTIONS": {"options": "-c deadlock_timeout=60s"}}})
    import django
    import psycopg
    logging.disable(logging.CRITICAL)
    warnings.simplefilter("ignore")
    django.setup()
    from django.core.management import call_command
    call_command("migrate", verbosity=0)
    return judge(cases(os.path.abspath(folder)), psycopg.connect(host=host, port=port, user=user, dbname=name, autocommit=True), only)


if __name__ == "__main__":
    sys.exit(main())
