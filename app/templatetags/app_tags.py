import re

from django import template
from django.template.loader import render_to_string
from django.utils.html import conditional_escape
from django.utils.safestring import mark_safe

from app.helpers import path_with_query

register = template.Library()

@register.simple_tag
def path(*parts, **params):
    return path_with_query(''.join(str(part) for part in parts), **params)


@register.inclusion_tag('shared/steps.html')
def steps(names, current):
    names = names.split()

    return {'steps': names, 'current': names.index(current)}


@register.simple_tag
def svg_icon(name, class_name=''):
    return render_to_string(f'icons/{name}.html', {'class': class_name})


@register.simple_tag(takes_context=True)
def provide(context, name, value=True):
    context['layout'][name] = value

    return ''


@register.simple_block_tag(takes_context=True)
def content_for(context, content, name):
    context['layout'][name] = content

    return ''


# Rails resolves the events index to the root route, so its page links point at "/".
@register.simple_tag(takes_context=True)
def page_path(context, page):
    request = context['request']
    path = '/' if request.path == '/events' else request.path

    return path_with_query(path, **{**request.GET.dict(), 'page': page})


@register.filter
def to_sentence(items):
    items = [str(item) for item in items]

    if len(items) < 3:
        return ' and '.join(items)

    return f'{", ".join(items[:-1])}, and {items[-1]}'


@register.filter
def simple_format(text):
    text = conditional_escape(re.sub(r'\r\n?', '\n', text or ''))
    paragraphs = re.split(r'\n\n+', text) if text.strip() else []

    while paragraphs and not paragraphs[-1]:
        paragraphs.pop()


    return mark_safe('\n\n'.join(
        f'<p>{re.sub(r"([^\n]\n)(?=[^\n])", r"\1<br />", paragraph)}</p>' for paragraph in paragraphs or ['']
    ))
