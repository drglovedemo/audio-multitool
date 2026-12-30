"""Opening web addresses so that a dead route costs a moment and Cancel works at once (v.8.26.0). No Qt.

Python alone tries a site's addresses one after another, each for the whole time limit: on a computer whose IPv6 leads
nowhere, a site with two such addresses took a minute to connect. Here they race (RFC 8305, "Happy Eyeballs"): the next one
starts a quarter of a second after the last, or at once when that one failed, IPv6 and IPv4 in turn, and the first that
connects is used. No kind of address is left out, so a network with only one of them works too.

Everything that waits (looking the name up, connecting, the secure handshake, the answer, the download) looks at the
``cancel`` token every ``LOOK_S``. The certificate is checked against the site's *name*, as always: this module only
chooses the way there. ``urllib`` does the rest (redirects, proxies, errors).

Imported only when something is fetched: the internet code takes a moment to load (start-up rule).
"""
from __future__ import annotations

import errno
import http.client
import selectors
import socket
import ssl
import threading
import time
import urllib.request

NEXT_AFTER_S = 0.25             # head start of each address before the next one is tried as well (RFC 8305)
LOOK_S = 0.1                    # how often a wait looks whether it was cancelled
# The ways a connection says "on my way" (Windows, others), and "there is no such route from this computer"
UNDER_WAY = {errno.EINPROGRESS, errno.EWOULDBLOCK, errno.EAGAIN, getattr(errno, 'WSAEWOULDBLOCK', errno.EWOULDBLOCK)}
NO_ROUTE = {errno.ENETUNREACH, errno.EHOSTUNREACH, errno.EADDRNOTAVAIL, errno.EAFNOSUPPORT}


def _check(cancel) -> None:
    if cancel is not None:
        cancel.check()


# ---------- finding the way ----------

def _look_up(host: str, port: int, until: float, cancel) -> list[tuple]:
    """The site's addresses. The system's look-up cannot be stopped, so it runs on a thread of its own: cancelled, or too
    late, nobody waits for it any more and it ends by itself when the system answers."""
    answer: list = []
    ready = threading.Event()

    def ask():
        try:
            answer.append(socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM))
        except BaseException as error:
            answer.append(error)
        ready.set()
    threading.Thread(target=ask, name='look-up', daemon=True).start()
    while not ready.wait(LOOK_S):
        _check(cancel)
        if time.monotonic() > until:
            raise TimeoutError('timed out')
    _check(cancel)
    if isinstance(answer[0], BaseException):
        raise answer[0]
    if not answer[0]:
        raise OSError('the name has no address')
    return answer[0]


def in_turn(found: list[tuple]) -> list[tuple]:
    """The addresses with the two kinds in turn, beginning with the kind the system put first; else in its order."""
    first = [address for address in found if address[0] == found[0][0]]
    others = [address for address in found if address[0] != found[0][0]]
    mixed = []
    while first or others:
        mixed += first[:1] + others[:1]
        first, others = first[1:], others[1:]
    return mixed


def _begin(address: tuple) -> tuple[socket.socket, int]:
    """Start connecting to one address without waiting: (the socket, 0 or the system's error number)."""
    family, kind, protocol, _name, where = address
    sock = socket.socket(family, kind, protocol)
    try:
        sock.setblocking(False)
        return sock, sock.connect_ex(where)
    except BaseException:
        sock.close()
        raise


def connect(host: str, port: int, timeout: float, cancel=None) -> socket.socket:
    """A connection to the first of the site's addresses that answers, at the latest after ``timeout`` seconds in all.
    Raises the OSError that says most when none does, or Cancelled. The other attempts are closed either way."""
    until = time.monotonic() + timeout
    waiting = in_turn(_look_up(host, port, until, cancel))
    errors: list[OSError] = []
    trying: set[socket.socket] = set()
    won = None
    next_at = 0.0                   # when the next address joins the race
    with selectors.DefaultSelector() as answers:
        try:
            while won is None:
                _check(cancel)
                now = time.monotonic()
                if now > until:
                    raise TimeoutError('timed out')
                if waiting and (now >= next_at or not trying):
                    next_at = now + NEXT_AFTER_S
                    try:
                        sock, problem = _begin(waiting.pop(0))
                    except OSError as error:        # this computer cannot even begin (no IPv6 at all)
                        errors.append(error)
                        next_at = 0.0
                        continue
                    trying.add(sock)
                    if problem and problem not in UNDER_WAY:
                        errors.append(OSError(problem, _words(problem)))
                        trying.remove(sock)
                        sock.close()
                        next_at = 0.0
                        continue
                    answers.register(sock, selectors.EVENT_WRITE)
                if not trying:
                    if not waiting:
                        raise _telling(errors)
                    continue
                pause = min(LOOK_S, max(0.0, next_at - now)) if waiting else LOOK_S
                for key, _events in answers.select(pause):
                    sock = key.fileobj
                    answers.unregister(sock)
                    trying.remove(sock)
                    problem = sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                    if problem or won is not None:
                        if problem:
                            errors.append(OSError(problem, _words(problem)))
                            next_at = 0.0           # no need to wait for the next one
                        sock.close()
                    else:
                        won = sock
            return won
        finally:
            for sock in trying:
                sock.close()


def _words(problem: int) -> str:
    return errno.errorcode.get(problem, 'error')


def _telling(errors: list[OSError]) -> OSError:
    """Of the reasons why no address worked: "refused" says more than "no route from here"."""
    return next((error for error in reversed(errors) if error.errno not in NO_ROUTE), errors[-1])


# ---------- waiting for the site ----------

class _Patient:
    """In front of a socket class: it waits in short stretches, so Cancel is seen, and gives up after ``limit`` seconds
    without anything from the other side (what the time limit meant before)."""
    cancel = None
    limit = 30.0

    def be_patient(self, limit: float, cancel):
        self.limit, self.cancel = limit, cancel
        self.settimeout(LOOK_S)
        return self

    def _wait(self, do, *given):
        until = time.monotonic() + self.limit
        while True:
            _check(self.cancel)
            try:
                return do(*given)
            except TimeoutError:
                if time.monotonic() > until:
                    raise

    def recv_into(self, *given):
        return self._wait(super().recv_into, *given)

    def recv(self, *given):
        return self._wait(super().recv, *given)

    def sendall(self, *given):
        """What is sent is one short question: it goes at once, and could not be taken up again half-way."""
        self.settimeout(self.limit)
        try:
            return super().sendall(*given)
        finally:
            self.settimeout(LOOK_S)


class _Socket(_Patient, socket.socket):
    @classmethod
    def around(cls, sock: socket.socket) -> _Socket:
        return cls(sock.family, sock.type, sock.proto, fileno=sock.detach())


class _SecureSocket(_Patient, ssl.SSLSocket):
    def do_handshake(self, block=False):
        return self._wait(super().do_handshake)


class _Way:
    """In front of http.client's connections: the race above instead of one address after another."""
    cancel = None

    def _connect_plain(self):
        self.sock = _Socket.around(connect(self.host, self.port, self.timeout, self.cancel))
        self.sock.be_patient(self.timeout, self.cancel)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        if self._tunnel_host:                       # through a proxy
            self._tunnel()


class _Http(_Way, http.client.HTTPConnection):
    def connect(self):
        self._connect_plain()


class _Https(_Way, http.client.HTTPSConnection):
    def connect(self):
        self._connect_plain()
        name = self._tunnel_host or self.host       # the certificate must be for this name, whichever address answered
        self.sock = self._context.wrap_socket(self.sock, server_hostname=name, do_handshake_on_connect=False)
        self.sock.be_patient(self.timeout, self.cancel)
        self.sock.do_handshake()


# ---------- for urllib ----------

class Request(urllib.request.Request):
    """A request that can be cancelled while it waits. Redirects keep the token (``Redirects``)."""

    def __init__(self, url: str, *, agent: str, cancel=None):
        super().__init__(url, headers={'User-Agent': agent})
        self.cancel = cancel


class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        following = super().redirect_request(req, fp, code, msg, headers, newurl)
        if following is not None:
            following.cancel = getattr(req, 'cancel', None)
        return following


def _made(kind, request):
    def make(host, **given):
        connection = kind(host, **given)
        connection.cancel = getattr(request, 'cancel', None)
        return connection
    return make


class HttpHandler(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_made(_Http, req), req)


class HttpsHandler(urllib.request.HTTPSHandler):
    """``context``: a checking one (``core.system.ssl_context``)."""

    def __init__(self, context: ssl.SSLContext):
        context.sslsocket_class = _SecureSocket
        super().__init__(context=context)

    def https_open(self, req):
        return self.do_open(_made(_Https, req), req, context=self._context)


def opener(context: ssl.SSLContext, redirects: urllib.request.HTTPRedirectHandler | None = None):
    """What opens a ``Request``: ``opener(...).open(request, timeout=30)``. ``timeout``: seconds until a connection must
    stand, and the longest silence after that."""
    return urllib.request.build_opener(HttpHandler(), HttpsHandler(context), redirects or Redirects())
