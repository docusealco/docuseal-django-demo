from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.utils import timezone

from esignature.models import Account, Attendee, DocusealTemplate, Event, normalize_email

INPUT_CLASS = (
    'block h-11 w-full rounded-md border border-neutral-500 px-3.5 text-base placeholder:text-neutral-500 '
    'focus:border-black focus:ring-1 focus:ring-black focus:outline-none'
)
TEXTAREA_CLASS = (
    'block w-full rounded-md border border-neutral-500 px-3.5 py-2.5 text-base placeholder:text-neutral-500 '
    'focus:border-black focus:ring-1 focus:ring-black focus:outline-none'
)
FILE_INPUT_CLASS = (
    'block w-full cursor-pointer rounded-md border border-dashed border-neutral-500 p-5 text-sm text-neutral-500 '
    'hover:border-neutral-400 file:mr-4 file:cursor-pointer file:rounded-md file:border-0 file:bg-black file:px-3 '
    'file:py-1.5 file:text-base file:text-white'
)


def input_attrs(**attrs):
    return {'class': INPUT_CLASS, **attrs}


class LoginForm(AuthenticationForm):
    username = forms.EmailField(widget=forms.EmailInput(input_attrs(autofocus=True, autocomplete='email')))
    password = forms.CharField(strip=False, widget=forms.PasswordInput(input_attrs(autocomplete='current-password')))

    error_messages = {**AuthenticationForm.error_messages, 'invalid_login': 'The email or password is incorrect.'}


class SignupForm(forms.ModelForm):
    password = forms.CharField(
        strip=False, widget=forms.PasswordInput(input_attrs(autocomplete='new-password', minlength=6))
    )

    class Meta:
        model = Account
        fields = ['name', 'email']
        labels = {'name': 'Organization name'}
        widgets = {
            'name': forms.TextInput(input_attrs(autofocus=True, autocomplete='organization')),
            'email': forms.EmailInput(input_attrs(autocomplete='email')),
        }

    def clean_email(self):
        return normalize_email(self.cleaned_data['email'])

    def clean_password(self):
        password = self.cleaned_data['password']

        password_validation.validate_password(password, self.instance)

        return password

    def save(self, commit=True):
        account = super().save(commit=False)
        account.set_password(self.cleaned_data['password'])

        if commit:
            account.save()

        return account


class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = ['name', 'kind', 'starts_on', 'description']
        labels = {'kind': 'Event type', 'starts_on': 'Date'}
        widgets = {
            'name': forms.TextInput(input_attrs(autofocus=True, autocomplete='off')),
            'kind': forms.RadioSelect({'class': 'sr-only'}),
            'starts_on': forms.DateInput(input_attrs(type='date'), format='%Y-%m-%d'),
            'description': forms.Textarea({'class': TEXTAREA_CLASS, 'rows': 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        earliest = min(filter(None, [timezone.localdate(), self.instance.starts_on]))

        self.fields['starts_on'].widget.attrs['min'] = earliest.isoformat()

    def clean_starts_on(self):
        starts_on = self.cleaned_data['starts_on']

        if 'starts_on' in self.changed_data and starts_on < timezone.localdate():
            raise forms.ValidationError("The date can't be in the past.")

        return starts_on


class AttendeeForm(forms.ModelForm):
    class Meta:
        model = Attendee
        fields = ['name', 'email']
        labels = {'name': 'Full name'}
        widgets = {
            'name': forms.TextInput(input_attrs(autocomplete='name')),
            'email': forms.EmailInput(input_attrs(autocomplete='email')),
        }

    def clean_email(self):
        email = normalize_email(self.cleaned_data['email'])

        if self.instance.event.attendees.filter(email=email).exists():
            raise forms.ValidationError('This email is already registered for this event.')

        return email


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    widget = MultipleFileInput

    def clean(self, data, initial=None):
        clean_file = super().clean
        files = data if isinstance(data, (list, tuple)) else [data]

        return [clean_file(file, initial) for file in files or [None]]


class TemplateUploadForm(forms.Form):
    files = MultipleFileField(
        widget=MultipleFileInput({'class': FILE_INPUT_CLASS, 'accept': 'application/pdf'}),
        error_messages={'required': 'Please upload at least one PDF.'},
    )
    name = forms.CharField(
        required=False,
        label='Name (optional)',
        widget=forms.TextInput(input_attrs(placeholder='Defaults to the file name')),
    )


class TemplateChoiceForm(forms.Form):
    template = forms.ModelChoiceField(
        queryset=DocusealTemplate.objects.none(),
        error_messages={'required': 'Please choose one of your templates.'},
    )

    def __init__(self, *args, templates, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['template'].queryset = templates


class SignerForm(forms.Form):
    role = forms.CharField(required=False, widget=forms.HiddenInput)
    name = forms.CharField(label='Full name', widget=forms.TextInput(input_attrs()))
    email = forms.EmailField(required=False, label='Email (optional)', widget=forms.EmailInput(input_attrs()))

    def submitter_attrs(self):
        return {name: value for name, value in self.cleaned_data.items() if value}


SignerFormSet = forms.formset_factory(SignerForm, extra=0, min_num=1, validate_min=True)


class InviteForm(forms.Form):
    send_email = forms.BooleanField(
        required=False, widget=forms.CheckboxInput({'id': 'send-email', 'class': 'size-4 accent-black'})
    )
    subject = forms.CharField(required=False, widget=forms.TextInput(input_attrs()))
    body = forms.CharField(required=False, label='Message', widget=forms.Textarea({'class': TEXTAREA_CLASS, 'rows': 9}))

    def message(self):
        message = {name: self.cleaned_data[name] for name in ['subject', 'body'] if self.cleaned_data[name]}

        return message or None


class ArchiveFilterForm(forms.Form):
    archived = forms.BooleanField(required=False)


class DocumentFilterForm(forms.Form):
    TABS = [('attendees', 'Event registrations'), ('sent', 'One-off'), ('archived', 'Archived')]

    tab = forms.ChoiceField(required=False, choices=TABS)
