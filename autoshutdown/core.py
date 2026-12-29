#
# core.py
#
# Copyright (C) 2012 Calum Lind <calumlind@gmail.com>
# Copyright (C) 2009 Ray Chen <chenrano2002@gmail.com>
#
# Basic plugin template created by:
# Copyright (C) 2008 Martijn Voncken <mvoncken@gmail.com>
# Copyright (C) 2007-2009 Andrew Resch <andrewresch@gmail.com>
# Copyright (C) 2009 Damien Churchill <damoxc@gmail.com>
#
# Deluge is free software.
#
# You may redistribute it and/or modify it under the terms of the
# GNU General Public License, as published by the Free Software
# Foundation; either version 3 of the License, or (at your option)
# any later version.
#
# deluge is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
# See the GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with deluge.    If not, write to:
#   The Free Software Foundation, Inc.,
#   51 Franklin Street, Fifth Floor
#   Boston, MA  02110-1301, USA.
#
#    In addition, as a special exception, the copyright holders give
#    permission to link the code of portions of this program with the OpenSSL
#    library.
#    You must obey the GNU General Public License in all respects for all of
#    the code used other than OpenSSL. If you modify file(s) with this
#    exception, you may extend this exception to your version of the file(s),
#    but you are not obligated to do so. If you do not wish to do so, delete
#    this exception statement from your version. If you delete this exception
#    statement from all source files in the program, then also delete it here.
#
# Modified for Deluge 2.2, December 2026.
import logging
import time
import uuid
import math
from twisted.internet import reactor, threads
from deluge import component
from deluge.configmanager import ConfigManager
from deluge.core.rpcserver import export
from deluge.plugins.pluginbase import CorePluginBase
from .power import ACTIONS, supported, perform

log = logging.getLogger(__name__)
DEFAULTS = dict(enabled=False, system_state='shutdown', once=True, delay=60,
                wait_all=True, cancel_new=True, sound=True, notify_only=False)
EVENTS = {'TorrentFinishedEvent':'finished', 'TorrentAddedEvent':'added',
          'TorrentResumedEvent':'resumed', 'TorrentStateChangedEvent':'changed'}

class Core(CorePluginBase):
    def enable(self):
        self.cfg = ConfigManager('autoshutdown.conf', DEFAULTS.copy())
        self.timer = None
        self.pending = None
        if self.cfg['delay'] < 5:
            self.cfg['delay'] = 5
            self.cfg.save()
        self.running = False
        self.live = True
        self.actions = supported()
        self.tracked = set()
        self.handled = set()
        self.note = ''
        self.retry = 0
        self.watch = reactor.callLater(1, self.scan)
        if self.cfg['system_state'] not in self.actions or not self.cfg.config.get('gtk3_reviewed'):
            self.cfg['enabled'] = False
            self.cfg['gtk3_reviewed'] = True
            self.cfg.save()
        for event, name in EVENTS.items():
            component.get('EventManager').register_event_handler(event,getattr(self,name))

    def disable(self):
        self.live = False
        if self.watch.active():
            self.watch.cancel()
        self.cancel()
        for event, name in EVENTS.items():
            component.get('EventManager').deregister_event_handler(event,getattr(self,name))

    def update(self):
        pass

    def cancel(self):
        self.pending = None
        if self.timer and self.timer.active():
            self.timer.cancel()
        self.timer = None

    def added(self, tid, *args):
        self.handled.discard(tid)
        self.tracked.discard(tid)
        if self.cfg['cancel_new'] and self.timer:
            self.cancel()
            self.note = 'Cancelled because a torrent was added.'

    def resumed(self, tid, *args):
        # Resuming a seed is not a new download.
        t = component.get('TorrentManager').torrents.get(tid)
        if t is not None and self.snapshot(t)['state'] == 'Downloading':
            self.changed(tid, 'Downloading')

    def changed(self, tid, state, *args):
        if not self.live or not self.cfg['enabled']:
            return
        if state == 'Downloading' and tid not in self.handled:
            if tid not in self.tracked and self.cfg['cancel_new'] and self.pending:
                self.cancel()
                self.note = 'Cancelled because a download started.'
            self.tracked.add(tid)
        elif state == 'Seeding' and tid in self.tracked:
            self.finished(tid)

    def snapshot(self, torrent):
        status = dict(torrent.get_status(['state', 'is_finished']))
        status['moving_storage'] = getattr(torrent, 'moving_storage', False) is True
        return status

    def scan(self):
        if not self.live:
            return
        try:
            if not self.cfg['enabled'] or self.running:
                return
            torrents = dict(component.get('TorrentManager').torrents)
            self.tracked.intersection_update(torrents)
            self.handled.intersection_update(torrents)
            for tid, torrent in torrents.items():
                st = self.snapshot(torrent)
                if st['state'] == 'Downloading' and not st.get('is_finished'):
                    if tid in self.handled and not self.timer:
                        self.handled.discard(tid)
                    self.changed(tid, 'Downloading')
                elif tid in self.tracked and (st['state'] == 'Seeding' or
                        (st['state'] == 'Paused' and st.get('is_finished'))):
                    self.finished(tid)
        except Exception:
            log.exception('AutoShutdown could not read torrent state')
            self.note = 'Could not read torrent state. Check the daemon log.'
        finally:
            if self.live:
                self.watch = reactor.callLater(2, self.scan)

    def busy(self):
        moving = False
        for torrent in list(component.get('TorrentManager').torrents.values()):
            status = self.snapshot(torrent)
            if status['moving_storage'] or status['state'] == 'Moving':
                moving = True
                continue
            if status['state'] in ('Checking','Allocating') or (
                    not status.get('is_finished',False) and status['state'] != 'Seeding'):
                return status['state']
        return 'moving' if moving else False

    def finished(self, tid, *args):
        if not self.live or not self.cfg['enabled'] or self.running or tid in self.handled:
            return
        self.tracked.discard(tid)
        self.handled.add(tid)
        self.cancel()
        self.note = 'Completion detected. Checking the queue…'
        self.retry = 0
        self.timer = reactor.callLater(1, self.schedule)

    def wait_for_queue(self):
        if not self.cfg['wait_all']:
            return False
        try:
            reason = self.busy()
        except Exception:
            log.exception('AutoShutdown queue check failed')
            reason = 'queue unavailable'
        if not reason:
            return False
        self.note = 'Waiting for the queue (' + reason + ').'
        if reason == 'moving' or self.retry < 15:
            self.retry += 1
            self.timer = reactor.callLater(2, self.schedule)
        else:
            self.note = 'Queue still busy. Waiting for another completion.'
        return True

    def schedule(self):
        self.timer = None
        if not self.live or not self.cfg['enabled']:
            return
        if self.wait_for_queue():
            return
        self.note = 'Countdown active.'
        delay = self.cfg['delay']
        self.pending = (uuid.uuid4().hex, time.monotonic() + delay)
        self.timer = reactor.callLater(delay,self.fire)

    @export(auth_level=5)
    def monitor(self):
        if not self.cfg['enabled']:
            text = 'Off. ' + self.note
        elif self.pending:
            text = 'Countdown active.'
        elif self.timer:
            text = self.note
        elif self.tracked:
            text = 'Watching %d download(s).' % len(self.tracked)
        else:
            text = self.note or 'Ready. Waiting for a new download to finish.'
        return dict(status=text, countdown=self.countdown(), enabled=self.cfg['enabled'])

    @export(auth_level=5)
    def countdown(self):
        if not self.pending:
            return {}
        key, deadline = self.pending
        return dict(key=key, seconds=max(0, math.ceil(deadline-time.monotonic())),
                    notify_only=self.cfg['notify_only'], action=self.cfg['system_state'], sound=self.cfg['sound'],
                    wait_all=self.cfg['wait_all'], duration=self.cfg['delay'])

    @export(auth_level=10)
    def respond(self, key, choice):
        # An old window must never affect a later download.
        if not self.pending or self.pending[0] != key or choice not in ('cancel','now'):
            return False
        self.cancel()
        self.note = 'Countdown cancelled.'
        if choice == 'now':
            self.fire()
        return True

    def fire(self):
        self.pending = None
        self.timer = None
        if not self.live or not self.cfg['enabled'] or self.running:
            return
        if self.wait_for_queue():
            return
        action = self.cfg['system_state']
        if action not in self.actions:
            return
        if self.cfg['once']:
            self.cfg['enabled'] = False
            self.cfg.save()
        if self.cfg['notify_only']:
            self.note = 'Notification finished. No power action requested.'
            return
        self.note = 'Power action requested.'
        self.running = True
        threads.deferToThread(perform,action).addCallbacks(self.done,self.failed)

    def done(self, value):
        self.running = False

    def failed(self, failure):
        self.running = False
        self.note = 'Power request failed. Check the daemon log.'
        log.error('AutoShutdown power request failed: %s',failure.getErrorMessage())

    @export(auth_level=5)
    def get_config(self):
        result = {key:self.cfg[key] for key in DEFAULTS}
        result['actions'] = self.actions
        return result

    @export(auth_level=10)
    def set_config(self, config):
        if set(config) != set(DEFAULTS):
            raise ValueError('Incomplete preferences')
        if any(type(config[k]) is not type(v) for k,v in DEFAULTS.items()):
            raise ValueError('Invalid preference type')
        if config['system_state'] not in ACTIONS or not 5 <= config['delay'] <= 86400:
            raise ValueError('Invalid action or delay')
        if config['enabled'] and config['system_state'] not in self.actions:
            raise ValueError('Unsupported power action')
        self.cancel()
        self.note = ''
        self.tracked.clear()
        for key,value in config.items():
            self.cfg[key] = value
        self.cfg.save()
        return True
