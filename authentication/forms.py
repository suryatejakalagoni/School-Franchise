from django import forms

from .models import Campus, UserProfile


class CampusCreateForm(forms.ModelForm):
    class Meta:
        model = Campus
        fields = ['name', 'city', 'owner', 'address', 'phone']
        widgets = {
            'address': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._user = user
        self._owner_auto_assigned = False

        if user is None:
            return

        try:
            role = user.profile.role
        except UserProfile.DoesNotExist:
            return

        if role == 'OWNER':
            self.fields.pop('owner', None)
            self._owner_auto_assigned = True
        elif role == 'SUPERADMIN' or user.is_superuser:
            qs = UserProfile.objects.filter(role='OWNER').select_related('user').order_by('user__username')
            self.fields['owner'].queryset = qs

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self._owner_auto_assigned and self._user is not None:
            instance.owner = self._user.profile
        if commit:
            instance.save()
        return instance


class CampusEditForm(forms.ModelForm):
    class Meta:
        model = Campus
        fields = ['name', 'code', 'city', 'owner', 'address', 'phone']
        widgets = {
            'address': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._user = user

        self.fields['owner'].queryset = (
            UserProfile.objects.filter(role='OWNER')
            .select_related('user')
            .order_by('user__username')
        )
        self.fields['code'].help_text = (
            'Unique identifier for this campus. Default format: PREFX-NNN. '
            'Editing requires uniqueness across all campuses.'
        )

        try:
            role = user.profile.role if user else None
        except UserProfile.DoesNotExist:
            role = None

        self.show_owner_warning = (
            role == 'OWNER' and not (user and user.is_superuser)
        )

    def clean_code(self):
        value = self.cleaned_data.get('code', '').strip()
        if Campus.objects.filter(code=value).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('This code is already used by another campus.')
        return value

    def save(self, commit=True):
        original_owner_id = None
        if self.instance.pk:
            original_owner_id = Campus.objects.get(pk=self.instance.pk).owner_id

        instance = super().save(commit=False)

        if original_owner_id is not None and instance.owner_id != original_owner_id:
            instance.previous_owner_id = original_owner_id

        if commit:
            instance.save()
        return instance
