from rest_framework import serializers


def validate_unique_name(serializer, model, name, **scope):
    """`name`, trimmed, if no other row in `scope` has it (any letter case).

    `scope` defaults to the organization: validate_unique_name(self, Brand, name).
    Pass another, e.g. branch=branch, for rows unique inside a parent.
    """
    name = name.strip()
    if not name:
        raise serializers.ValidationError('This field may not be blank.')
    scope = scope or {'organization': serializer.context['organization']}
    if any(value is None for value in scope.values()):
        return name  # the parent is missing; its own field reports that
    rows = model.objects.filter(name__iexact=name, **scope)
    if serializer.instance is not None:
        rows = rows.exclude(pk=serializer.instance.pk)
    if rows.exists():
        raise serializers.ValidationError(f'A {model._meta.verbose_name} with this name already exists here.')
    return name
