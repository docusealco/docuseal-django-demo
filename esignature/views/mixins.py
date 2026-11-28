from functools import cached_property

from esignature.forms import ArchiveFilterForm


class ArchiveFilterMixin:
    @cached_property
    def archived(self):
        form = ArchiveFilterForm(self.request.GET)

        return form.is_valid() and form.cleaned_data['archived']

    def get_context_data(self, **kwargs):
        return super().get_context_data(archived=self.archived, **kwargs)
