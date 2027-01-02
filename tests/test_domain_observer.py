"""
 * Copyright(c) 2026 Sven Trittler
 *
 * This program and the accompanying materials are made available under the
 * terms of the Eclipse Public License v. 2.0 which is available at
 * http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
 * v. 1.0 which is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause
"""

from PySide6.QtCore import QCoreApplication

from dds_access import dds_data


class Observer:
    """Stands in for the thread that observes a domain."""
    created = []

    def __init__(self, domain_id, queue, on_ready, on_failure):
        self.on_ready, self.on_failure = on_ready, on_failure
        self.created.append(self)

    def start(self):
        pass

    stop = wait = start


def test_only_the_current_observer_of_a_domain_counts(monkeypatch):
    monkeypatch.setattr(dds_data, "BuiltInObserver", Observer)
    data = dds_data.DdsData()
    events = []
    ready, failed = lambda domain: events.append(domain), lambda domain, detail: events.append((domain, detail))
    data.domain_ready_signal.connect(ready)
    data.domain_initialization_failed_signal.connect(failed)
    try:
        data.add_domain(77)
        first = Observer.created[-1]
        first.on_ready()
        QCoreApplication.processEvents()
        assert events == [77] and data.the_domains[77].ready
        first.on_failure("no network")
        QCoreApplication.processEvents()
        assert events == [77, (77, "no network")] and not data.the_domains[77].ready

        data.remove_domain(77)
        data.add_domain(77)
        first.on_ready()
        first.on_failure("late")
        QCoreApplication.processEvents()
        assert len(events) == 2 and not data.the_domains[77].ready
        Observer.created[-1].on_ready()
        QCoreApplication.processEvents()
        assert events[2:] == [77]
    finally:
        data.remove_domain(77)
        data.domain_ready_signal.disconnect(ready)
        data.domain_initialization_failed_signal.disconnect(failed)
