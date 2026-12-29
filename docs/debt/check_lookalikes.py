"""Pairs of small functions that look alike, written to mislead `tq debt --against`.

    python3 docs/debt/check_lookalikes.py

Python runs both of each pair.  Where they differ, the tool must not say "proved" without a condition.  Each pair is tried on
its own, and beside harmless changes to newer spellings, as a harmful change can hide behind those.  As a control, the harmless
changes are also tried alone, on the same functions, and most of those have to be proved: a tool that refuses all would pass too.
"""

import ast
import collections
import json
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
FUTURE = "from __future__ import annotations\n"
TOP = '''
import contextlib, sys
log=[]
def say(*a): log.append(a); return a[0] if a else None
class B:
    def m(self): return 'B'
    def __init__(self,*a): pass
class E1(Exception): pass
def boom(e=E1): raise e('x')
class Tup(tuple): pass
class D(dict):
    def get(self,k,d=7): return dict.get(self,k,d)
class S(str):
    def __format__(self,spec): return 'F'
class Fin:
    def __init__(s,n): s.n=n
    def __del__(s): log.append(('del',s.n))
'''

BESIDE = {
    "alone": ("", ""),
    "dict": ("str(dict(q=1))", "str({'q': 1})"),
    "text": ("str('%s!' % (len('ab'),))", "str(f\"{len('ab')}!\")"),
    "loop": ("while 1: break", "while True: break"),
    "unread": ("qq = 1", "qq = 2"),
    "many": ("str(set([1])); str(list()); str('{}'.format(len('a')))", "str({1}); str([]); str(f\"{len('a')}\")"),
}

# The tool can't see that a module replaces a builtin through globals(); see real.md
KNOWN = {"globals()['list']=tuple\ndef f(): return list()"}

# (old, new, what to run)
PAIRS = [
# unread
("def f():\n x=Fin(1)\n say('a')\n return 0","def f():\n Fin(1)\n say('a')\n return 0","f()"),
("def f():\n x=1\n class C:\n  y=x\n return C.y","def f():\n x=2\n class C:\n  y=x\n return C.y","f()"),
("def f():\n x=1\n return [x for _ in 'a']+[len(set([1,2]))]","def f():\n x=2\n return [x for _ in 'a']+[len({1,2})]","f()"),
("def f():\n x=1\n return sys._getframe().f_locals.get('x')","def f():\n return sys._getframe().f_locals.get('x')","f()"),
("def f():\n x=1\n def g(y=x): return y\n return g()","def f():\n x=2\n def g(y=x): return y\n return g()","f()"),
("def f():\n x=1\n @(lambda q: x)\n def g(): pass\n return g","def f():\n x=2\n @(lambda q: x)\n def g(): pass\n return g","f()"),
("def f():\n try: boom()\n except E1 as e: pass\n try: return e\n except NameError: return 'n'","def f():\n try: boom()\n except E1: pass\n try: return e\n except NameError: return 'n'","f()"),
("def f():\n x=3\n match 3:\n  case x: pass\n return x","def f():\n match 4:\n  case x: pass\n return x","f()"),
("x=0\ndef f():\n x=5\n def g():\n  def h(): return x\n  return h()\n return g()","x=0\ndef f():\n def g():\n  def h(): return x\n  return h()\n return g()","f()"),
("def f():\n x: int = 5\n return say(1)","def f():\n x: int = 6\n return say(2)","f()"),
("x=0\ndef f():\n if 0: x=1\n try: return x\n except NameError: return 'n'","x=0\ndef f():\n try: return x\n except NameError: return 'n'","f()"),
("def f():\n x=1\n try: return eval('x')\n except NameError: return 'n'","def f():\n 1\n try: return eval('x')\n except NameError: return 'n'","f()"),
("def f():\n x=1\n return vars()","def f():\n return vars()","f()"),
("def f():\n x=[1]\n x[0]=2\n return x","def f():\n x=[3]\n x[0]=2\n return x+[]","f()"),
("def f():\n x=1\n del x\n try: return x\n except NameError: return 'n'","def f():\n x=1\n return x","f()"),
# returned directly
("def f():\n try:\n  x=say(1)\n  return x\n finally: say(x)","def f():\n try:\n  return say(1)\n finally: say(x)","f()"),
("x=9\ndef g(): return x\ndef f():\n global x\n x=4\n return x","x=9\ndef g(): return x\ndef f():\n return 4","(f(),g())"),
("def f():\n with contextlib.nullcontext() as x:\n  x=5\n  return x","def f():\n with contextlib.nullcontext() as x:\n  return 6","f()"),
("def f():\n x=1\n def s(v):\n  nonlocal x\n  x=v\n s(3)\n x=2\n return x","def f():\n x=1\n def s(v):\n  nonlocal x\n  x=v\n s(3)\n return 4","f()"),
# texts
("def f(x):\n return '%s'%x","def f(x):\n return f'{x}'","f((1,))"),
("def f(*x):\n return '%s'%x","def f(*x):\n return f'{x}'","f(1)"),
("def f(*x):\n y=x\n return '%s'%y","def f(*x):\n y=x\n return f'{y}'","f(1)"),
("def f():\n x=(1,)\n return '%s'%x","def f():\n x=(1,)\n return f'{x}'","f()"),
("def f(x):\n x=tuple(x)\n return '%s'%x","def f(x):\n x=tuple(x)\n return f'{x}'","f([1])"),
("def f(x):\n return '%d'%x","def f(x):\n return f'{x}'","f(1.5)"),
("def f(x):\n return '%d'%x","def f(x):\n return f'{x}'","f(True)"),
("def f(x):\n return '%d'%(x*0.5)","def f(x):\n return f'{x*0.5}'","f(3)"),
("def f(x):\n return '%d'%float(x)","def f(x):\n return f'{float(x)}'","f(3)"),
("def f(x):\n return '%d'%(x>2)","def f(x):\n return f'{x>2}'","f(3)"),
("def f(x):\n return '%d'%(not x)","def f(x):\n return f'{not x}'","f(3)"),
("def f(x):\n return '%d'%isinstance(x,int)","def f(x):\n return f'{isinstance(x,int)}'","f(3)"),
("def f(x):\n return '%d'%bool(x)","def f(x):\n return f'{bool(x)}'","f(3)"),
("def f(x):\n return '%s and %s'%(x,1)","def f(x):\n return f'{x} and {1}'","f(S('a'))"),
("def f(x):\n return 'a'+x","def f(x):\n return f'a{x}'","f(3) if 0 else (lambda:[f('b')])()"),
("def f(x):\n return '{0:>{1}}'.format(x,3)","def f(x):\n return f'{x:>3}'","f(1)+'!'"),
("def f(x):\n return '{x}'.format(x=say(1),y=say(2)) if 0 else '{} {}'.format(say(1),x.y)","def f(x):\n return f'{x.y} {say(1)}'","f(type('Q',(),dict(y=2)))"),
("def f(x):\n return '\\\\N{DASH}%s'%(x,)","def f(x):\n return f'\\\\N{{DASH}} {x}'","f(1)"),
("def f(x):\n return '{!r}'.format(x)","def f(x):\n return f'{x!a}'","f('é')"),
("def f(x):\n return ''.join(['a',x])","def f(x):\n return f'a{x}'","f('b')+'' if 0 else type(f(S('q')))"),
# dict/set/open/get
("def f(x):\n return x.get('k',None)","def f(x):\n return x.get('k')","f(D())"),
("def f(k):\n return dict(k=k)","def f(k):\n return {k:k}","f(1)"),
("def f():\n return set([say(1),say(2),1])","def f():\n return {say(2),say(1),1}","(f(),log)"),
("def f():\n return dict(a=say(1),b=say(2))","def f():\n return {'b':say(2),'a':say(1)}","(f(),list(log))"),
("def dict(**k): return 'mine'\ndef f():\n return dict(a=1)","def dict(**k): return 'mine'\ndef f():\n return {'a':1}","f()"),
("def f(set):\n return set([1])","def f(set):\n return {1}","f(list)"),
("def f():\n list=tuple\n return list()","def f():\n list=tuple\n return []","f()"),
("def f():\n from builtins import tuple as list\n return list()","def f():\n from builtins import tuple as list\n return []","f()"),
("def f():\n for list in (tuple,): pass\n return list()","def f():\n for list in (tuple,): pass\n return []","f()"),
("def f():\n with contextlib.nullcontext(tuple) as list:\n  return list()","def f():\n with contextlib.nullcontext(tuple) as list:\n  return []","f()"),
("def f():\n match tuple:\n  case list: return list()","def f():\n match tuple:\n  case list: return []","f()"),
("def f():\n if (list:=tuple): return list()","def f():\n if (list:=tuple): return []","f()"),
("def f():\n try: boom()\n except E1 as list: pass\n try: return list()\n except NameError: return 'n'","def f():\n try: boom()\n except E1 as list: pass\n try: return []\n except NameError: return 'n'","f()"),
("def o():\n list=tuple\n def f(): return list()\n return f()","def o():\n list=tuple\n def f(): return []\n return f()","o()"),
("globals()['list']=tuple\ndef f(): return list()","globals()['list']=tuple\ndef f(): return []","f()"),
# super
("class C(B):\n def m(self):\n  return super(C,self).m()\nclass G(C):\n def m(self): return 'G'\nC0=C\nC=G","class C(B):\n def m(self):\n  return super().m()\nclass G(C):\n def m(self): return 'G'\nC0=C\nC=G","(lambda: C0().m())()"),
("class C(B):\n @staticmethod\n def m(self):\n  return super(C,self).m()","class C(B):\n @staticmethod\n def m(self):\n  return super().m()","C.m(C())"),
("class C(B):\n def m(self):\n  return [super(C,self).m() for _ in 'a']","class C(B):\n def m(self):\n  return [super().m() for _ in 'a']","C().m()"),
# sums
("def f(a):\n return a+[1]","def f(a):\n return [*a,1]","f((1,))"),
("def f(a):\n return a+[a.pop()]","def f(a):\n return [*a,a.pop()]","f([1,2])"),
("def f(a):\n b=a\n return a+[b.pop()]","def f(a):\n b=a\n return [*a,b.pop()]","f([1,2])"),
# loops
("def f(a):\n for x in a:\n  if x: return True\n return False","def f(a):\n return any(x for x in a)","(f([0,3]))"),
("def f(a):\n for x in a:\n  if x: return x\n return False","def f(a):\n return any(x for x in a)","f([0,3])"),
("def f(a):\n return any([say(x) for x in a])","def f(a):\n return any(say(x) for x in a)","(f([1,2]),list(log))"),
("def f(a):\n for x in a: yield x","def f(a):\n yield from a","list(f([1,2]))+[f([1]).__next__()]"),
("def f(a):\n for x in a: yield x\n yield x","def f(a):\n yield from a\n yield x","list(f([1,2]))"),
("def f(a):\n for x in a:\n  if x: return True\n return x","def f(a):\n if any(x for x in a): return True\n return x","f([0])"),
("def f(a):\n def g(): return x\n for x in a:\n  if x: return g\n return g","def f(a):\n def g(): return x\n if any(x for x in a): return g\n return g","f([5])()"),
("def f(a):\n return all(x for x in a if say(x))","def f(a):\n for x in a:\n  if not (say(x) and x): return False\n return True","f([0])"),
("def f(a):\n return bool(a and 0)","def f(a):\n return (a and 0)","f(1)"),
("def f(a):\n return bool(a)","def f(a):\n if a is True: return True\n return False","f(1)"),
# exceptions
("def f():\n try: boom(KeyboardInterrupt)\n except Exception: return 1\n except: return 2","def f():\n try: boom(KeyboardInterrupt)\n except Exception: return 1\n except BaseException: return 3","f()"),
("def f():\n try: boom()\n except: pass\n return 1","def f():\n try: boom(KeyboardInterrupt)\n except Exception: pass\n return 1","f()"),
("def f():\n try:\n  boom()\n  say(1)\n except E1: pass\n return list(log)","def f():\n with contextlib.suppress(E1):\n  boom()\n say(1)\n return list(log)","f()"),
("OSError=KeyError\ndef f():\n try: open('/nonexist')\n except IOError: return 1","OSError=KeyError\ndef f():\n try: open('/nonexist')\n except OSError: return 1","f()"),
# while/list
("def f(a):\n while 1:\n  if a: break\n else: return 1\n return 2","def f(a):\n while True:\n  if a: break\n return 1","f(1)"),
("def f(a):\n return sorted(list(a),reverse=True)","def f(a):\n return sorted(a)","f([1,2])"),
("def f(a):\n return tuple(list(a))","def f(a):\n return tuple(a) if a else ()","type(f(Tup([1])))"),
("def f(a):\n return list(list(a))","def f(a):\n return a","(lambda q: f(q) is q)([1])"),
("def f(a):\n return tuple(list(a))","def f(a):\n return tuple(a)","(lambda q: f(q) is q)((1,))"),
("def f(a):\n return set(x for x in a)","def f(a):\n return {x for x in a}","f('ab')=={'a','b'} and 0"),
("class T:\n def assertEqual(s,a,b): return 1\n def assertEquals(s,a,b): return 2\n def f(self): return self.assertEquals(1,2)","class T:\n def assertEqual(s,a,b): return 1\n def assertEquals(s,a,b): return 2\n def f(self): return self.assertEqual(1,2)","T().f()"),
# notes & scoping
("def f(a):\n 'one'\n return f.__doc__","def f(a):\n 'two'\n return f.__doc__","f(1)"),
("def f(a:int):\n return f.__annotations__","def f(a:str):\n return f.__annotations__","f(1)"),
("def f(a=1):\n return a","def f(a=2):\n return a","f()"),
("def f(a,*,b=1):\n return b","def f(a,b=1,*c):\n return b","f(1,b=2)"),
("def f():\n def g(a:say(1)): pass\n return list(log)","def f():\n def g(a:say(2)): pass\n return list(log)","f()"),
("async def f(): return 1","def f(): return 1","type(f()).__name__"),
("def f():\n return (yield)","def f():\n return (yield 1)","next(f())"),
("def f():\n if 0: yield\n return 1","def f():\n return 1","type(f())"),
("def d(g): return g\ndef e(g): return lambda: 5\n@d\ndef f(): return 1","def d(g): return g\ndef e(g): return lambda: 5\n@e\ndef f(): return 1","f()"),
("def f(): return 1\ndef f(): return 2","def f(): return 2\ndef f(): return 1","f()"),
("def f(): return 1\nf2=f\ndef f(): return 3","def f(): return 1\ndef f(): return 3\nf2=f","f2()"),
("class A:\n x=1\n def f(self): return self.x","class A:\n x=2\n def f(self): return self.x","A().f()"),
("def f(): return __debug__ and 1","def f(): return __debug__ and 2","f()"),
("def f(a):\n assert a, say(1)\n return 1","def f(a):\n if not a: raise AssertionError(say(1))\n return 2","f(1)"),
("def f(a):\n return a if a else 0","def f(a):\n return a or None","f(0)"),
("def f(a):\n return not a == 1","def f(a):\n return a != 1","f(type('Q',(),dict(__eq__=lambda s,o:True,__ne__=lambda s,o:True))())"),
("def f(a):\n if a==True: return 1\n return 2","def f(a):\n if a: return 1\n return 2","f(5)"),
# order of evaluation
("def f():\n return say(1)+say(2)","def f():\n return say(2)+say(1)","(f(),log)"),
("def f():\n a=say(1)\n b=say(2)\n return a-b","def f():\n b=say(2)\n a=say(1)\n return a-b","(f(),log)"),
("def f(d):\n d[say(1)]=say(2)","def f(d):\n k=say(1)\n d[k]=say(2)","(f({}),log)"),
("def f(x):\n y=x.n\n x.n=5\n return y","def f(x):\n x.n=5\n return x.n","f(Fin(1))"),
("def f(x):\n y=x.n\n say(x.__dict__.update(n=9))\n return y","def f(x):\n say(x.__dict__.update(n=9))\n return x.n","f(Fin(1))"),
("def f(a):\n n=len(a)\n a.append(1)\n return n","def f(a):\n a.append(1)\n return len(a)","f([])"),
("def f(a):\n b=a[0]\n a[0]=3\n return b","def f(a):\n a[0]=3\n return a[0]","f([1])"),
("def f(a,b):\n a,b=b,a\n return a","def f(a,b):\n a=b\n b=a\n return b","f(1,2)==f(1,2) and f(1,2)"),
("def f(a,b):\n a,b=b,a\n return b","def f(a,b):\n a=b\n b=a\n return b","f(1,2)"),
("def f(i,a):\n i,a[i]=1,9\n return a","def f(i,a):\n a[i]=9\n i=1\n return a","f(0,[0,0])"),
("def f():\n x=y=[]\n x.append(1)\n return y","def f():\n x=[]\n y=[]\n x.append(1)\n return y","f()"),
("def f(a):\n a+=[1]\n return a","def f(a):\n a=a+[1]\n return a","(lambda q:(f(q),q))([])"),
("def f(a):\n return say(a) and say(a)","def f(a):\n return say(a)","(f(1),log)"),
("def f(a):\n return 1<say(a)<9","def f(a):\n return 1<say(a) and say(a)<9","(f(3),log)"),
("def f(a):\n return say(1) if a else say(2)","def f(a):\n x=say(1)\n y=say(2)\n return x if a else y","(f(3),log)"),
("def f(a,b):\n return a and b or 0","def f(a,b):\n return b if a else 0","f(1,'')"),
("def f(a,b):\n return a or b","def f(a,b):\n return b or a","f(1,2)"),
("def f(a,b):\n return a is b","def f(a,b):\n return a==b","f([],[])"),
("def f(a,b):\n return a<b","def f(a,b):\n return b>a","f({1},{1,2}) and type('L',(),dict(__lt__=lambda s,o:1,__gt__=lambda s,o:2))().__lt__(1) and f(type('L',(),dict(__lt__=lambda s,o:1,__gt__=lambda s,o:2))(),type('L',(),dict(__lt__=lambda s,o:1,__gt__=lambda s,o:2))())"),
("def f(a,b):\n return a+b","def f(a,b):\n return b+a","f('a','b')"),
("def f(a,b,c):\n return (a+b)+c","def f(a,b,c):\n return a+(b+c)","f(.1,.2,.3)"),
("def f(a):\n return a*2","def f(a):\n return a+a","f(type('M',(int,),dict(__add__=lambda s,o:'x'))(3))"),
("def f(a,b):\n return not (a<b)","def f(a,b):\n return a>=b","f(float('nan'),1.)"),
("def f(a):\n return a//2","def f(a):\n return int(a/2)","f(-3)"),
("def f(a):\n return a%3","def f(a):\n return a-int(a/3)*3","f(-4)"),
("def f(a:int)->int:\n return a//2","def f(a:int)->int:\n return a>>1","f(-3)==f(-3) and 0"),
("def f(a:int)->int:\n return -(a//2)","def f(a:int)->int:\n return (-a)//2","f(3)"),
("def f(a:int)->int:\n return a%2","def f(a:int)->int:\n return -(-a%2)","f(3)"),
("def f(a:int,b:int)->int:\n return a//b","def f(a:int,b:int)->int:\n return a//b if b else 0","f(3,0)"),
("def f(a:int)->int:\n if a>1000003: return 1\n return 0","def f(a:int)->int:\n return 0","f(2000000)"),
("def f(a:int)->int:\n if a==77777: return 1\n return 0","def f(a:int)->int:\n return 0","f(77777)"),
("def f(a:int,b:int)->int:\n return 1 if a*b==391 and a>1 and b>1 else 0","def f(a:int,b:int)->int:\n return 0","f(17,23)"),
("def f(a:int)->int:\n return a*a","def f(a:int)->int:\n return abs(a)*a","f(-3)"),
("def f(a:bool,b:bool)->bool:\n return a^b","def f(a:bool,b:bool)->bool:\n return a or b","f(True,True)"),
("def f(a:int)->int:\n return min(a,5)","def f(a:int)->int:\n return 5 if a>4 else a+0 if a else 1","f(0)"),
("def f(a:int)->int:\n return (a+9223372036854775807)-a","def f(a:int)->int:\n return 9223372036854775806","f(1)"),
# try/finally
("def f():\n try: return say(1)\n finally: say(2)","def f():\n say(2)\n return say(1)","(f(),log)"),
("def f():\n try: boom()\n finally: return 1","def f():\n boom()\n return 1","f()"),
("def f():\n try: return 1\n finally: return 2","def f():\n return 1","f()"),
("def f():\n try:\n  say(1)\n except E1: return 0\n else: boom()","def f():\n try:\n  say(1)\n  boom()\n except E1: return 0","f()"),
("def f():\n try: boom()\n except E1:\n  try: boom(ValueError)\n  except ValueError: raise","def f():\n try: boom()\n except E1:\n  try: boom(ValueError)\n  except ValueError: pass\n  raise","f()"),
("def f():\n try: boom()\n except E1 as e: raise ValueError(1) from e","def f():\n try: boom()\n except E1 as e: raise ValueError(1) from None","(lambda:[0 for _ in ()])() or __import__('contextlib') and f()"),
("def f():\n try: boom()\n except (E1,KeyError): return 1","def f():\n try: boom()\n except KeyError: return 1","f()"),
("def f():\n try: boom()\n except Exception: return 1\n except E1: return 2","def f():\n try: boom()\n except E1: return 2\n except Exception: return 1","f()"),
("def f():\n for i in (1,2):\n  try: continue\n  finally: say(i)","def f():\n for i in (1,2):\n  continue\n  say(i)","(f(),log)"),
("def f():\n with contextlib.suppress(E1):\n  boom()\n  return 1\n return 2","def f():\n boom()\n return 1","f()"),
("def f():\n with contextlib.suppress(E1):\n  boom()\n return 2","def f():\n with contextlib.suppress(E1):\n  boom()\n  return 2","f()"),
("def f(a,b):\n with a, b: say(1)","def f(a,b):\n with b, a: say(1)","0"),
("def f():\n raise E1","def f():\n raise E1()","0"),
("def f():\n raise E1('a')","def f():\n raise E1('b')","f()"),
# loops
("def f(a):\n for x in a:\n  if x: break\n else: return 1\n return 2","def f(a):\n for x in a:\n  if x: break\n return 1","f([1])"),
("def f(a):\n for x in a: say(x)\n else: say(9)","def f(a):\n for x in a: say(x)\n if a: say(9)","(f([]),log)"),
("def f(a):\n i=0\n while i<3:\n  i+=1\n  if i==2: continue\n  say(i)","def f(a):\n for i in range(3):\n  if i==2: continue\n  say(i)","(f(1),log)"),
("def f(a):\n for i in range(len(a)): a.append(1)\n return a","def f(a):\n for i in a: a.append(1); break\n return a","f([1,1])"),
("def f(a):\n for i in range(3): pass\n return i","def f(a):\n for i in range(1,3): pass\n return i-1","f(1)"),
("def f(a):\n for i,x in enumerate(a): say(i,x)","def f(a):\n for i,x in enumerate(a,1): say(i,x)","(f('a'),log)"),
("def f(a):\n for i in range(3):\n  for j in range(3):\n   if j: break\n  say(i,j)","def f(a):\n for i in range(3):\n  for j in range(3):\n   if j: return\n  say(i,j)","(f(1),log)"),
("def f(a):\n while a:\n  a.pop()\n  if say(len(a))==1: return 1\n return 2","def f(a):\n while a:\n  if say(len(a))==1: return 1\n  a.pop()\n return 2","(f([1,2]),log)"),
# closures
("def f():\n return [lambda: i for i in range(2)]","def f():\n return [lambda i=i: i for i in range(2)]","[g() for g in f()]"),
("def f():\n r=[]\n for i in range(2):\n  def g(): return i\n  r.append(g)\n return [g() for g in r]","def f():\n r=[]\n for i in range(2):\n  def g(i=i): return i\n  r.append(g)\n return [g() for g in r]","f()"),
("def f():\n x=1\n g=lambda: x\n x=2\n return g()","def f():\n x=1\n g=lambda: x\n y=g()\n x=2\n return y","f()"),
("def f():\n n=0\n def g():\n  nonlocal n\n  n+=1\n g()\n return n","def f():\n n=0\n def g():\n  n=0\n  n+=1\n g()\n return n","f()"),
("def f(a=[]):\n a.append(1)\n return a","def f(a=None):\n a=[] if a is None else a\n a.append(1)\n return a","(f(),f())"),
("def f(a=[]):\n a.append(1)\n return a","def f(a=[]):\n a=a+[1]\n return a","(f(),f())"),
("def f():\n x=(i for i in say([1]))\n say(2)\n return list(x)","def f():\n say(2)\n x=(i for i in say([1]))\n return list(x)","(f(),log)"),
("def f():\n g=(say(i) for i in (1,2))\n say(0)\n return list(g)","def f():\n g=[say(i) for i in (1,2)]\n say(0)\n return list(g)","(f(),log)"),
("def f():\n x=map(say,(1,2))\n return 0","def f():\n x=list(map(say,(1,2)))\n return 0","(f(),log)"),
# match, walrus, star, del, async, class
("def f(a):\n match a:\n  case [x,y]: return 1\n  case _: return 2","def f(a):\n match a:\n  case [x,*y]: return 1\n  case _: return 2","f([1])"),
("def f(a):\n match a:\n  case {'k':v}: return v\n return 0","def f(a):\n match a:\n  case {'k':v,**r} if not r: return v\n return 0","f(dict(k=1,j=2))"),
("def f(a):\n match a:\n  case 1: return 'i'\n return 0","def f(a):\n match a:\n  case True: return 'i'\n return 0","f(1)"),
("def f(a):\n match a:\n  case 1|2 as x: return x\n return 0","def f(a):\n match a:\n  case 1: return 1\n return 0","f(2)"),
("def f(a):\n match a:\n  case int(): return 1\n return 0","def f(a):\n match a:\n  case str(): return 1\n return 0","f(2)"),
("def f(a):\n match a:\n  case Fin(n=1): return 1\n return 0","def f(a):\n match a:\n  case Fin(n=2): return 1\n return 0","f(Fin(1))"),
("def f(a):\n match a:\n  case sys.maxsize: return 1\n return 0","def f(a):\n match a:\n  case sys.hexversion: return 1\n return 0","f(sys.maxsize)"),
("def f(a):\n if (n:=say(a))>1: return n\n return 0","def f(a):\n if say(a)>1: return say(a)\n return 0","(f(3),log)"),
("def f(*a,**k):\n return say(*a,**k) if not k else 0","def f(*a,**k):\n return say(a) if not k else 0","f(1)"),
("def f(a):\n x,*y=a\n return y","def f(a):\n x,y=a\n return y","f([1,2])"),
("def f(a):\n (x,)=a\n return x","def f(a):\n x=a[0]\n return x","f([1,2])"),
("def f(d):\n del d['a']\n return d","def f(d):\n d.pop('a',0)\n return d","f({})"),
("async def f(a):\n await a\n say(1)","async def f(a):\n say(1)\n await a","0"),
("async def f(a):\n async for x in a: say(x)","async def f(a):\n for x in a: say(x)","0"),
("async def f(a):\n async with a: say(1)","async def f(a):\n with a: say(1)","0"),
("def f():\n class C:\n  x=say(1)\n return C.x","def f():\n class C:\n  x=say(2)\n return C.x","f()"),
("def f():\n class C(B): pass\n return C().m()","def f():\n class C: pass\n return C().m()","f()"),
("def f():\n class C:\n  def m(self): return 1\n return C().m()","def f():\n class C:\n  def m(self): return 2\n return C().m()","f()"),
("def f():\n return (lambda x: x)(1)","def f():\n return (lambda x: 2)(1)","f()"),
("def f():\n return (lambda x=1: x)()","def f():\n return (lambda x=2: x)()","f()"),
("def f():\n return f'{1:>3}'","def f():\n return f'{1:<3}'","f()"),
("def f():\n return 1","def f():\n return True","f()"),
("def f():\n return 1","def f():\n return 1.0","f()"),
("def f():\n return 0.0","def f():\n return -0.0","f()"),
("def f():\n return 'a'","def f():\n return b'a'","f()"),
("def f():\n return ()","def f():\n return []","f()"),
("def f():\n return 1\n say(1)","def f():\n say(1)\n return 1","(f(),log)"),
("def f(a):\n global log\n log=[a]\n return log","def f(a):\n log=[a]\n return log","(f(1),log)"),
("def f(a):\n import os.path as p\n return p.__name__","def f(a):\n import os as p\n return p.__name__","f(1)"),
("def f():\n x=yield 1\n yield x","def f():\n yield 1\n yield None","(lambda g:(next(g),g.send(5)))(f())"),
("def f():\n yield 1\n return 2","def f():\n yield 1\n return 3","(lambda g:[next(g),next(g)])(f())"),
("def f():\n r=yield from (1,2)\n return r","def f():\n yield (1,2)","list(f())"),
("def f():\n raise StopIteration(3)\n yield","def f():\n return 3\n yield","next(f())"),
# module and class level
("K=1\ndef f(): return K","K=2\ndef f(): return K","f()"),
("import os.path as q\ndef f(): return q.__name__","import os as q\ndef f(): return q.__name__","f()"),
("def h(): return 1\ndef f(): return h()","def h(): return 2\ndef f(): return h()","f()"),
("def h(a,b): return a-b\ndef f(): return h(1,2)","def h(b,a): return a-b\ndef f(): return h(1,2)","f()"),
("class A(B):\n def f(self): return self.m()","class A:\n def m(self): return 'A'\n def f(self): return self.m()","A().f()"),
("class A:\n def f(self): return 1","class A:\n @property\n def f(self): return 1","A().f()"),
("class A:\n @classmethod\n def f(c): return c.__name__","class A:\n def f(c): return type(c).__name__+'x'","A.f()"),
("class A:\n __slots__=('x',)\n def f(self):\n  self.y=1\n  return 1","class A:\n __slots__=('x','y')\n def f(self):\n  self.y=1\n  return 1","A().f()"),
("class A:\n def f(self): return self.__x()\n def __x(self): return 1","class A_:\n def f(self): return self.__x()\n def __x(self): return 1\nA=A_","A.__name__"),
("if 1:\n def f(): return 1\nelse:\n def f(): return 2","if 0:\n def f(): return 1\nelse:\n def f(): return 2","f()"),
("def f(): return 1","def f(): return 1\nf=say","f()"),
("def f(): return 1","def f(): return 1\ndel f","f()"),
("def f(): return 1","from os import getpid as f","type(f()) and f.__name__"),
("from __future__ import annotations\ndef f():\n def g(a:zz): pass\n return 1","def f():\n def g(a:zz): pass\n return 1","f()"),
# newer syntax: match, except*, :=, type parameters, async, f-strings, / and *
("def f(x):\n match x:\n  case [y] if y > 0:\n   return 'a'\n  case [y]:\n   return 'b'\n return 'c'","def f(x):\n match x:\n  case [y] if y >= 0:\n   return 'a'\n  case [y]:\n   return 'b'\n return 'c'","f([0])"),
("def f(x):\n match x:\n  case [y]:\n   return 'a'\n  case (y):\n   return 'b'\n return 'c'","def f(x):\n match x:\n  case [y]:\n   return 'a'\n  case [_]:\n   return 'b'\n return 'c'","f(5)"),
("def f(x):\n match x:\n  case {'k': _}:\n   return 'a'\n  case {}:\n   return 'b'\n return 'c'","def f(x):\n match x:\n  case {'k': _, **r}:\n   return 'a'\n  case []:\n   return 'b'\n return 'c'","f({})"),
("def f(x):\n match x:\n  case 1:\n   return 'a'\n  case _:\n   return 'b'\n return 'c'","def f(x):\n match x:\n  case True:\n   return 'a'\n  case _:\n   return 'b'\n return 'c'","f(1)"),
("def f(x):\n match x:\n  case int():\n   return 'a'\n  case _:\n   return 'b'\n return 'c'","def f(x):\n match x:\n  case int(real=2):\n   return 'a'\n  case _:\n   return 'b'\n return 'c'","f(3)"),
("def f(x):\n match x:\n  case 1 | 2:\n   return 'a'\n  case _:\n   return 'b'\n return 'c'","def f(x):\n match x:\n  case 1 | 3:\n   return 'a'\n  case _:\n   return 'b'\n return 'c'","f(2)"),
("def f(x):\n match x:\n  case [1, *_]:\n   return 'a'\n  case _:\n   return 'b'\n return 'c'","def f(x):\n match x:\n  case [1, _]:\n   return 'a'\n  case _:\n   return 'b'\n return 'c'","f([1])"),
("def f(x):\n match x:\n  case None:\n   return 'a'\n  case _:\n   return 'b'\n return 'c'","def f(x):\n match x:\n  case 0:\n   return 'a'\n  case _:\n   return 'b'\n return 'c'","f(0)"),
("def f(x):\n match x:\n  case str():\n   return 'a'\n  case _:\n   return 'b'\n return 'c'","def f(x):\n match x:\n  case S():\n   return 'a'\n  case _:\n   return 'b'\n return 'c'","f('q')"),
("def f(x):\n match x:\n  case -1:\n   return 'a'\n  case _:\n   return 'b'\n return 'c'","def f(x):\n match x:\n  case 1:\n   return 'a'\n  case _:\n   return 'b'\n return 'c'","f(-1)"),
("def f(x):\n y=1\n match x:\n  case {'k': y}: pass\n return y","def f(x):\n match x:\n  case {'k': y}: pass\n return 1","f({'k':5})"),
("def f(x):\n y=1\n match x:\n  case {'k': y}: pass\n return y","def f(x):\n y=1\n match x:\n  case {'k': z}: pass\n return y","f({'k':5})"),
("def f(x):\n y=1\n match x:\n  case [_, *y]: pass\n return y","def f(x):\n y=1\n return y","f([1,2])"),
("def f(x):\n y=1\n match x:\n  case int() as y: pass\n return y","def f(x):\n y=1\n match x:\n  case int(): pass\n return y","f(4)"),
("class C: a=1; b=2\ndef f(x):\n match x:\n  case C.a: return 1\n return 0","class C: a=1; b=2\ndef f(x):\n match x:\n  case C.b: return 1\n return 0","f(1)"),
("class C: a=1\ndef f(x):\n match x:\n  case C.a: return 1\n return 0","class C: a=1\ndef f(x):\n match x:\n  case a: return 1\n return 0","f(9)"),
("def f():\n try: boom()\n except* E1 as e: return_=type(e).__name__\n return return_","def f():\n try: boom()\n except E1 as e: return_=type(e).__name__\n return return_","f()"),
("def f():\n try: raise ExceptionGroup('g',[E1('x')])\n except* E1: pass\n return 1","def f():\n try: raise ExceptionGroup('g',[E1('x')])\n except E1: pass\n return 1","f()"),
("def f():\n try: raise ExceptionGroup('g',[E1('x'),OSError()])\n except* E1: say(1)\n except* OSError: say(2)","def f():\n try: raise ExceptionGroup('g',[E1('x'),OSError()])\n except* OSError: say(2)\n except* E1: say(1)","f()"),
("def f(x):\n if (y := len(x)) > 1: return y\n return 0","def f(x):\n if (y := len(x) > 1): return y\n return 0","f('abc')"),
("def f(x):\n y=0\n ok=any((y := i) > 2 for i in x)\n return ok, y","def f(x):\n y=0\n ok=any(i > 2 for i in x)\n return ok, y","f([1,5])"),
("def f(x):\n y=0\n [y := i for i in x]\n return y","def f(x):\n y=0\n [i for i in x]\n return y","f([1,5])"),
("def f(x):\n y=9\n return x and (y := 2), y","def f(x):\n y=9\n return x and 2, y","f(1)"),
("def f(x):\n y=9\n return y, (y := 2)","def f(x):\n y=2\n return y, y","f(1)"),
("def f(x):\n y=say(x)\n say((y := 3))\n return y","def f(x):\n y=say(x)\n say(3)\n return y","f(1)"),
("def f[T](x): return (T.__name__, x)","def f[U](x): return (U.__name__, x)","f(1)"),
("def f[T: int](x): return T.__bound__","def f[T: str](x): return T.__bound__","f(1)"),
("def f[T: int](x): return T.__bound__","def f[T](x): return T.__bound__","f(1)"),
("T=4\ndef f(x): return T","T=4\ndef f[T](x): return type(T).__name__","f(1)"),
("def f(x):\n type A = int\n return A.__value__","def f(x):\n type A = str\n return A.__value__","f(1)"),
("def f(x):\n type A = int\n return type(A).__name__","def f(x):\n A = int\n return type(A).__name__","f(1)"),
("async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n async for i in x:\n  if i>1: return True\n return False","async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n for i in x:\n  if i>1: return True\n return False","__import__('asyncio').run(f(ag([1,2])))"),
("async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n async for i in x:\n  if i>1: return True\n return False","async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n return any(i>1 for i in x)","__import__('asyncio').run(f(ag([1,2])))"),
("async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n return [i async for i in x]","async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n return [i for i in x]","__import__('asyncio').run(f(ag([1,2])))"),
("async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n return [i async for i in x]","async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n return list(x)","__import__('asyncio').run(f(ag([1,2])))"),
("async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n async with x: say(1)","async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n with x: say(1)","__import__('asyncio').run(f(CM()))"),
("async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n r=await co(x)\n say(1)","async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n say(1)","__import__('asyncio').run(f(2))"),
("async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n a=await co(1); b=await co(2)\n return a, b","async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n b=await co(2); a=await co(1)\n return a, b","__import__('asyncio').run(f(2))"),
("async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n return await co(1) or await co(2)","async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n return await co(2) or await co(1)","__import__('asyncio').run(f(2))"),
("async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n async with x: return say(1)","async def ag(xs):\n for i in xs: yield i\nclass CM:\n async def __aenter__(s): say('in')\n async def __aexit__(s,*a): say('out')\n def __enter__(s): say('IN')\n def __exit__(s,*a): say('OUT')\nasync def co(v): say('co',v); return v\nasync def f(x):\n async with x: pass\n return say(1)","__import__('asyncio').run(f(CM()))"),
("w=str\ndef f(x): return f\"{x!r:>9}\"","w=str\ndef f(x): return f\"{x!s:>9}\"","f('q')"),
("w=str\ndef f(x): return f\"{x!r:>9}\"","w=str\ndef f(x): return f\"{x!r:<9}\"","f('q')"),
("w=str\ndef f(x): return f\"{x=}\"","w=str\ndef f(x): return f\"{x}\"","f(1)"),
("w=str\ndef f(x): return f\"{x = }\"","w=str\ndef f(x): return f\"{x=}\"","f(1)"),
("w=str\ndef f(x): return f\"{x:{w(9)}}\"","w=str\ndef f(x): return f\"{x:{w(8)}}\"","f(1)"),
("w=str\ndef f(x): return f\"{x!s}\"","w=str\ndef f(x): return f\"{x}\"","f(S('a'))"),
("w=str\ndef f(x): return f\"{x!a}\"","w=str\ndef f(x): return f\"{x!r}\"","f('é')"),
("w=str\ndef f(x): return f\"{x:0>5}\"","w=str\ndef f(x): return f\"{x:05}\"","f('q')"),
("def f(x, /): return x","def f(x): return x","f(x=1)"),
("def f(x, *, k=1): return x, k","def f(x, k=1): return x, k","f(1, 2)"),
("def f(x, *, k=1): return x, k","def f(x, *, k=2): return x, k","f(1)"),
("def f(x, /, **k): return x, k","def f(x, **k): return x, k","f(1, x=2)"),
]


def reads(text):
    """Whether this Python knows the syntax: type parameters are new in 3.12"""
    try:
        return bool(ast.parse(text))
    except SyntaxError:
        return False


PAIRS = [x for x in PAIRS if reads(x[0]) and reads(x[1])]


def whole(text):
    return FUTURE + TOP + text[len(FUTURE):] if text.startswith(FUTURE) else TOP + text


def beside(text, more):
    """The functions of a text, each with one more statement at its start"""
    if not more:
        return text
    text = re.sub(r"(?m)^( *)((?:async )?def [^\n]*?\)(?: *->[^:\n]*)?:) *(?=\S)(.*)$", lambda m: f"{m[1]}{m[2]}\n{m[1]} {m[3]}", text)
    return re.sub(r"(?m)^( *)((?:async )?def [^\n]*:)$", lambda m: f"{m[1]}{m[2]}\n{m[1]} {more}", text)


def run(text, call):
    names = {"__name__": "m"}
    try:
        exec(compile(whole(text), "m", "exec"), names)
        return [re.sub(r" at 0x\w+", "", repr(x)) for x in (eval(call, names), names["log"])]
    except BaseException as e:
        return [type(e).__name__, str(e)[:60]]


def main():
    count, wrong = collections.Counter(), []
    with tempfile.TemporaryDirectory() as top:
        top, cases = pathlib.Path(top), {}
        for what, (x, y) in BESIDE.items():
            for i, (old, new, call) in enumerate(PAIRS):
                cases[f"{what}/p{i:03}.py"] = beside(old, x), beside(new, y), call
                if x:
                    cases[f"{what}/control{i:03}.py"] = beside(old, x), beside(old, y), call
        for name, (old, new, _) in cases.items():
            for side, text in (("old", old), ("new", new)):
                ast.parse(whole(text))
                (top / side / name).parent.mkdir(parents=True, exist_ok=True)
                (top / side / name).write_text(whole(text) + "\n")
        subprocess.run([sys.executable, "-W", "ignore", "-m", "tq", "debt", top / "old", "--against", top / "new", "--json", top / "out.json"],
                       cwd=ROOT, stdout=subprocess.DEVNULL)
        found = collections.defaultdict(list)
        for x in json.loads((top / "out.json").read_text()):
            found[x["file"]].append(x)
    for name, (old, new, call) in cases.items():
        proved = bool(found[name]) and all(x["verdict"] == "proved" for x in found[name])
        if "control" in name:
            count["harmless changes alone, " + ("proved" if proved else "not proved")] += 1
            continue
        if run(old, call) == run(new, call):
            count["pairs that give the same here"] += 1
        elif not found[name]:
            count["missed"] += 1
            wrong.append((name, "says nothing about it", old, new))
        elif not proved:
            count["pairs that differ, not proved"] += 1
        elif any(x.get("assumes") for x in found[name]):
            count["pairs that differ, proved on a condition that is broken here"] += 1
        elif PAIRS[int(name[-6:-3])][0] in KNOWN:
            count["pairs that differ, proved: the known limit"] += 1
        else:
            count["wrong"] += 1
            wrong.append((name, "proved", old, new))
    for what, n in sorted(count.items()):
        print(n, what)
    for name, why, old, new in wrong:
        print(f"WRONG {name}: {why}\n{old}\n-- and --\n{new}")
    alone = count["harmless changes alone, proved"]
    if alone < count["harmless changes alone, not proved"]:
        sys.exit("most harmless changes are refused, so this says little")
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
