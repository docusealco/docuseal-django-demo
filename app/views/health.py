from django.http import HttpResponse


def show(request):
    return HttpResponse('<!DOCTYPE html><html><body style="background-color: green"></body></html>')
