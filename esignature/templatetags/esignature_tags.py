from django import template
from django.urls import reverse

from esignature.models import Account, Status

register = template.Library()

STATUS_BADGE_CLASSES = {
    Status.DRAFT: 'border border-dashed border-neutral-400 text-neutral-600',
    Status.EXPIRED: 'border border-neutral-300 bg-neutral-100 text-neutral-600',
    Status.DECLINED: 'border border-red-200 bg-red-50 text-red-700',
    Status.AWAITING: 'border border-neutral-300 text-neutral-600',
    Status.OPENED: 'border border-neutral-950',
    Status.STARTED: 'border border-neutral-950',
    Status.COMPLETED: 'bg-black text-white',
}


@register.filter
def badge_classes(status):
    return STATUS_BADGE_CLASSES[status]


@register.inclusion_tag('shared/steps.html')
def steps(names, current):
    names = names.split()

    return {'steps': names, 'current': names.index(current)}


@register.simple_tag(takes_context=True)
def absolute_url(context, viewname, *args):
    return context['request'].build_absolute_uri(reverse(viewname, args=args))


@register.simple_tag
def demo_accounts(exclude=None):
    accounts = Account.objects.demo()

    return accounts.exclude(pk=exclude.pk) if exclude else accounts
