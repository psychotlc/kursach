from django import template

register = template.Library()

@register.filter
def index(list_obj, i):
    """
    Возвращает элемент списка по индексу.
    Использование в шаблоне: {{ my_list|index:0 }}
    """
    try:
        i = int(i)
        return list_obj[i]
    except (IndexError, TypeError, ValueError):
        return None

@register.filter
def get_item(dictionary, key):
    """
    Возвращает значение из словаря по ключу.
    Использование: {{ my_dict|get_item:"key" }}
    """
    try:
        return dictionary.get(key, "")
    except AttributeError:
        return ""