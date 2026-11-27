from app.helpers import authenticated, current_account, find, render


@authenticated
def show(request, template_id):
    template = find(current_account(request).docuseal_templates.active(), template_id)
    role = request.GET.get('role')
    role = role if role in template.roles else next(iter(template.roles), None)

    return render(request, 'template_previews/show.html', {'template': template, 'role': role})
