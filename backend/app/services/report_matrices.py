"""Shared matrix rows for the workspace, project deep dive, and WSR slides."""
from .metrics import unresolved_at


def customer_ticket_matrix(tickets, sample, start, cutoff, *, classified, client_telemetry):
    sc = sample.get('sc_metrics', {})
    customer = sample.get('delivery_metrics', {}).get('customer_tickets', {})
    eligible = [
        ticket for ticket in tickets
        if ticket.state != 'cancelled' and ticket.created_at < cutoff
        and (ticket.customer_classified or ticket.client_visible or ticket.client)
    ]
    covered = classified or bool(eligible)
    return {
        'scTotal': sc.get('total_tickets'),
        'scClosed': sc.get('closed'),
        'scOpen': sc.get('open'),
        'scAwaitingInfo': sc.get('await_info'),
        'scAwaitingChange': sc.get('await_change'),
        'scWindow': sc.get('reporting_window'),
        'customerRaised': sum(start <= t.created_at < cutoff for t in eligible) if covered else customer.get('new_this_week'),
        'customerClosed': sum(bool(t.closed_at and start <= t.closed_at < cutoff) for t in eligible) if covered else customer.get('closed'),
        'customerOpen': sum(unresolved_at(t, cutoff) for t in eligible) if covered else customer.get('pending'),
        'slaBreaches': sum(t.sla_breached and unresolved_at(t, cutoff) for t in eligible) if client_telemetry or any(t.sla_breached for t in eligible) else None,
    }


def regression_row(application, data_kind, metrics, totals, *, execution=None):
    return {
        'application': application,
        'dataKind': data_kind,
        'cases': metrics.get('cases'),
        'automatedCases': totals.get('automated_cases'),
        'automatedCoverage': metrics.get('automated'),
        'caught': totals.get('caught'),
        'escaped': totals.get('escaped'),
        'ct': metrics.get('ct', metrics.get('regression')),
        'flaky': metrics.get('flaky'),
        'execution': execution,
    }
