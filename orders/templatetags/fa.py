from django import template
register=template.Library()
FA=str.maketrans("0123456789","۰۱۲۳۴۵۶۷۸۹")
@register.filter
def fa(value):
    return str(value).translate(FA)
@register.filter
def toman(value):
    return f"{int(value):,}".translate(FA).replace(",","٬")
