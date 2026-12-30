"""Opening web addresses (core/net.py, v.8.26.0): a dead IPv6 or IPv4 route costs a moment, Cancel works in every phase,
and the certificate is still checked against the site's name. Everything happens on this computer: the "sites" are small
servers of these tests, and an address that never answers is a socket that never gets ready."""
from __future__ import annotations

import contextlib
import socket
import ssl
import threading
import time
import urllib.error
from pathlib import Path

import pytest

from core import net, proc, system
from core.errors import Cancelled

CERTIFICATE = Path(__file__).parent / 'certificates' / 'setup.test.pem'
ANSWER = b'HTTP/1.1 200 OK\r\nContent-Length: 5\r\nConnection: close\r\n\r\nhello'
SIX, FOUR = socket.AF_INET6, socket.AF_INET
QUICK = 2.0                     # "about a second", with room for a busy test computer


class Site:
    """A server on this computer. ``answer``: what it sends once it was asked (None: nothing, ever)."""

    def __init__(self, answer: bytes | None = ANSWER, secure: bool = False, mute: bool = False, proxy: bool = False):
        self.answer, self.mute, self.proxy = answer, mute, proxy        # mute: takes the connection and never says a word, not even hello
        self.context = None
        if secure:
            self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            self.context.load_cert_chain(CERTIFICATE)
        self.listener = socket.create_server(('127.0.0.1', 0))
        self.port = self.listener.getsockname()[1]
        self.asked, self.left = threading.Event(), threading.Event()    # a question came; the other side has gone
        self.questions: list[bytes] = []
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        while True:
            try:
                client, _ = self.listener.accept()
            except OSError:
                return
            with contextlib.suppress(OSError), client:
                client.settimeout(20)
                if self.mute:
                    self.asked.set()
                    while client.recv(4096):
                        pass
                    self.left.set()
                    continue
                if self.proxy:                      # it stands between: "CONNECT setup.test:443", then the site itself
                    self.questions.append(client.recv(4096))
                    client.sendall(b'HTTP/1.1 200 Connection established\r\n\r\n')
                if self.context is not None:
                    client = self.context.wrap_socket(client, server_side=True)
                with client:
                    self.questions.append(client.recv(4096))
                    self.asked.set()
                    if self.answer is not None:
                        client.sendall(self.answer)
                    if self.answer is not ANSWER:
                        while client.recv(4096):
                            pass
                    self.left.set()


@pytest.fixture
def site():
    made = []

    def make(*args, **kwargs) -> Site:
        made.append(Site(*args, **kwargs))
        return made[-1]
    yield make
    for one in made:
        one.listener.close()


class Addresses:
    """Stands in for the look-up and for the way to each address: 'dead' never answers, 'refused' and 'no route' fail at
    once, a Site is connected to. The kind (IPv6, IPv4) is only a label, so this runs on computers without IPv6 too."""

    def __init__(self, monkeypatch, *addresses):
        self.addresses, self.begun, self.sockets = addresses, [], []
        found = [(kind, socket.SOCK_STREAM, 0, '', where) for kind, where in addresses]
        monkeypatch.setattr(net.socket, 'getaddrinfo', lambda *a, **k: found)
        monkeypatch.setattr(net, '_begin', self.begin)
        self.partners = []

    def begin(self, address):
        kind, _type, _protocol, _name, where = address
        self.begun.append((kind, where))
        if where == 'no route':
            raise OSError(net.errno.ENETUNREACH, 'no route')
        if isinstance(where, Site):
            sock = socket.socket(FOUR, socket.SOCK_STREAM)
            sock.setblocking(False)
            problem = sock.connect_ex(('127.0.0.1', where.port))
        else:
            sock, partner = socket.socketpair()
            self.partners.append(partner)
            sock.setblocking(False)
            with contextlib.suppress(BlockingIOError):
                while sock.send(b'x' * 65536):      # full: never ready again, like an address that does not answer
                    pass
            problem = net.errno.ECONNREFUSED if where == 'refused' else net.errno.EINPROGRESS
        self.sockets.append(sock)
        return sock, problem

    def all_closed(self) -> bool:
        """(The winner's socket goes on inside another object, so it counts as closed here too.)"""
        return all(sock.fileno() == -1 for sock in self.sockets)


def get(url: str, cancel=None, timeout: float = 30, context=None) -> bytes:
    request = net.Request(url, agent='test', cancel=cancel)
    with net.opener(context or system.ssl_context()).open(request, timeout=timeout) as response:
        return response.read()


def trusting() -> ssl.SSLContext:
    """The app's own checking context, which also trusts the tests' certificate."""
    context = system.ssl_context()
    context.load_verify_locations(CERTIFICATE)
    return context


# ----- the race -----

@pytest.mark.parametrize('kinds', [(SIX, SIX, FOUR, FOUR), (FOUR, FOUR, SIX, SIX)])
def test_dead_addresses_of_one_kind_cost_a_moment(monkeypatch, site, kinds):
    """IPv6 that leads nowhere and working IPv4, and the other way round."""
    works = site()
    way = Addresses(monkeypatch, *zip(kinds, ('dead', 'dead', works, works)))
    began = time.monotonic()
    assert get(f'http://setup.test:{works.port}/') == b'hello'
    assert time.monotonic() - began < QUICK
    assert way.begun == [(kinds[0], 'dead'), (kinds[2], works)]         # the kinds in turn, no more than needed
    assert way.all_closed()


def test_a_working_first_address_is_used_alone(monkeypatch, site):
    works, other = site(), site()
    way = Addresses(monkeypatch, (SIX, works), (FOUR, other))
    assert get('http://setup.test/') == b'hello'
    assert way.begun == [(SIX, works)]


def test_addresses_that_fail_at_once_are_not_waited_for(monkeypatch, site):
    monkeypatch.setattr(net, 'NEXT_AFTER_S', 60)
    works = site()
    way = Addresses(monkeypatch, (SIX, 'no route'), (FOUR, 'refused'), (SIX, 'no route'), (FOUR, works))
    began = time.monotonic()
    assert get('http://setup.test/') == b'hello'
    assert time.monotonic() - began < QUICK and len(way.begun) == 4 and way.all_closed()


def test_a_real_refusal_is_heard(monkeypatch, site):
    gone, works = site(), site()
    gone.listener.close()
    way = Addresses(monkeypatch, (SIX, gone), (FOUR, works))
    assert get('http://setup.test/') == b'hello' and way.all_closed()


def test_no_address_answers(monkeypatch):
    way = Addresses(monkeypatch, (SIX, 'dead'), (FOUR, 'dead'), (SIX, 'dead'))
    began = time.monotonic()
    with pytest.raises(urllib.error.URLError) as error:
        get('https://setup.test/', timeout=1.0)
    assert isinstance(error.value.reason, TimeoutError)
    assert 0.9 < time.monotonic() - began < 1.0 + QUICK                 # one limit for all of them, not one each
    assert len(way.begun) == 3 and way.all_closed()


def test_the_reason_that_says_most(monkeypatch):
    Addresses(monkeypatch, (SIX, 'no route'), (FOUR, 'refused'), (SIX, 'no route'))
    with pytest.raises(urllib.error.URLError) as error:
        get('https://setup.test/')
    assert isinstance(error.value.reason, ConnectionRefusedError)


def test_a_name_that_is_not_found(monkeypatch):
    def unknown(*_a, **_k):
        raise socket.gaierror(11001, 'getaddrinfo failed')
    monkeypatch.setattr(net.socket, 'getaddrinfo', unknown)
    with pytest.raises(urllib.error.URLError) as error:
        get('https://setup.test/')
    assert isinstance(error.value.reason, socket.gaierror)


def test_the_kinds_take_turns_beginning_with_the_systems_choice():
    def one(kind, name):
        return kind, socket.SOCK_STREAM, 0, '', name
    order = net.in_turn([one(SIX, 'a'), one(SIX, 'b'), one(SIX, 'c'), one(FOUR, 'd')])
    assert [address[4] for address in order] == ['a', 'd', 'b', 'c']


# ----- the certificate -----

def test_the_certificate_is_checked_against_the_name(monkeypatch, site):
    secure = site(secure=True)
    Addresses(monkeypatch, (SIX, 'dead'), (FOUR, secure))
    assert get('https://setup.test/', context=trusting()) == b'hello'
    assert b'Host: setup.test' in secure.questions[0]
    with pytest.raises(urllib.error.URLError) as error:                 # the same server, the same address, another name
        get('https://other.test/', context=trusting())
    assert isinstance(error.value.reason, ssl.SSLCertVerificationError) and 'other.test' in str(error.value.reason)
    with pytest.raises(urllib.error.URLError) as error:                 # nobody this computer trusts signed it
        get('https://setup.test/')
    assert isinstance(error.value.reason, ssl.SSLCertVerificationError)


def test_through_a_proxy_the_certificate_is_the_sites_own(monkeypatch, site):
    proxy = site(secure=True, proxy=True)
    way = Addresses(monkeypatch, (SIX, 'dead'), (FOUR, proxy))
    monkeypatch.setattr(net.urllib.request, 'getproxies', lambda: {'https': f'http://proxy.test:{proxy.port}'})
    monkeypatch.setattr(net.urllib.request, 'proxy_bypass', lambda *_a: False)
    assert get('https://setup.test/', context=trusting()) == b'hello' and way.all_closed()
    assert proxy.questions[0].startswith(b'CONNECT setup.test:443')
    with pytest.raises(urllib.error.URLError) as error:
        get('https://other.test/', context=trusting())
    assert isinstance(error.value.reason, ssl.SSLCertVerificationError)


# ----- Cancel -----

def cancelled(token, call, when=None) -> float:
    """Press Cancel 0.3 s after ``when`` is set (or after the start) while ``call`` runs: how long it then took."""
    pressed = []

    def press():
        if when is not None:
            when.wait(10)
        time.sleep(0.3)
        pressed.append(time.monotonic())
        token.cancel()
    threading.Thread(target=press, daemon=True).start()
    with pytest.raises(Cancelled):
        call()
    return time.monotonic() - pressed[0]


def test_cancel_while_looking_the_name_up(monkeypatch):
    go = threading.Event()

    def slow(*_a, **_k):
        go.wait(20)
        return []
    monkeypatch.setattr(net.socket, 'getaddrinfo', slow)
    token = proc.CancelToken()
    assert cancelled(token, lambda: get('https://setup.test/', token)) < 1
    go.set()                                                            # the system answers: that thread ends
    until = time.monotonic() + 5
    while any(thread.name == 'look-up' for thread in threading.enumerate()):
        assert time.monotonic() < until
        time.sleep(0.02)


def test_cancel_while_connecting(monkeypatch):
    way, token = Addresses(monkeypatch, (SIX, 'dead'), (SIX, 'dead'), (FOUR, 'dead')), proc.CancelToken()
    threads = threading.active_count()
    assert cancelled(token, lambda: get('https://setup.test/', token)) < 1
    assert way.all_closed()
    until = time.monotonic() + 5
    while threading.active_count() > threads:
        assert time.monotonic() < until
        time.sleep(0.02)


@pytest.mark.parametrize('phase', ['the secure hello', 'the answer', 'the rest of the download'])
def test_cancel_while_waiting_for_the_site(monkeypatch, site, phase):
    where = (site(mute=True) if phase == 'the secure hello' else site(answer=None, secure=True) if phase == 'the answer'
             else site(answer=ANSWER.replace(b'5', b'50000'), secure=True))
    Addresses(monkeypatch, (FOUR, where))
    token = proc.CancelToken()
    assert cancelled(token, lambda: get('https://setup.test/', token, context=trusting()), where.asked) < 1
    assert where.left.wait(5)                                           # the connection was closed, not left open


def test_a_site_that_falls_silent_is_given_up(monkeypatch, site):
    where = site(answer=None)
    Addresses(monkeypatch, (FOUR, where))
    began = time.monotonic()
    with pytest.raises(TimeoutError):
        get('http://setup.test/', timeout=0.6)
    assert 0.5 < time.monotonic() - began < 0.6 + QUICK and where.left.wait(5)


def test_a_redirect_keeps_cancel(monkeypatch, site):
    last = site(answer=None)
    first = site(answer=f'HTTP/1.1 302 Found\r\nLocation: http://setup.test:{last.port}/\r\nContent-Length: 0\r\n'
                        'Connection: close\r\n\r\n'.encode())
    ways = iter([first, last])
    way = Addresses(monkeypatch, (FOUR, first))
    begin = way.begin
    monkeypatch.setattr(net, '_begin', lambda address: begin((*address[:4], next(ways))))
    token = proc.CancelToken()
    assert cancelled(token, lambda: get('http://setup.test/', token), last.asked) < 1


# ----- the installer, the updater and the covers use it -----

def test_an_install_can_be_cancelled_while_it_connects_and_says_so(monkeypatch, tmp_path):
    from app.setup import install, sources, texts
    monkeypatch.setattr(sources, '_recipes', lambda: sources.WINDOWS)
    Addresses(monkeypatch, (SIX, 'dead'), (FOUR, 'dead'))
    token, said = proc.CancelToken(), []
    assert cancelled(token, lambda: install.install('ffmpeg', cancel=token, folder=tmp_path / 'programs',
                                                    report=lambda percent, message=None: said.append((percent, message)))) < QUICK
    assert said == [(None, texts.STATUS_CONNECTING)]
    assert list((tmp_path / 'programs').iterdir()) == []


def test_an_install_with_every_address_dead_says_why(monkeypatch):
    from app.setup import install, texts
    monkeypatch.setattr(install, 'TIMEOUT_S', 0.5)
    Addresses(monkeypatch, (SIX, 'dead'), (FOUR, 'dead'))
    web = install.Web()
    for ask in (web.pin, web.text):
        with pytest.raises(install.SetupFailed) as error:
            ask('https://setup.test/latest')
        assert texts.REASON_TIMED_OUT in str(error.value) and 'setup.test' in str(error.value)


def test_a_cover_can_be_cancelled_while_it_connects(monkeypatch):
    from tools.downloader import logic
    Addresses(monkeypatch, (SIX, 'dead'), (FOUR, 'dead'))
    token = proc.CancelToken()
    assert cancelled(token, lambda: logic.fetch('https://setup.test/cover.jpg', token)) < 1


def test_a_cover_comes_over_the_address_that_works(monkeypatch, site):
    from tools.downloader import logic
    works = site()
    Addresses(monkeypatch, (SIX, 'dead'), (SIX, 'dead'), (FOUR, works))
    assert logic.fetch('http://setup.test/cover.jpg') == b'hello'


def test_nothing_of_the_internet_is_loaded_at_the_start():
    """core/net.py costs start-up time: only what fetches something may load it."""
    root = Path(__file__).resolve().parent.parent
    eager = [path for path in [*root.glob('core/*.py'), *root.glob('app/*.py'), *root.glob('tools/*/*.py')]
             for line in path.read_text('utf-8').splitlines()
             if line.startswith(('from . import', 'from core import')) and ' net' in line.replace(',', ' ').split('import')[1].split('#')[0].split()]
    assert eager == []
