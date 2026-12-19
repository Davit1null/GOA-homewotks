from django.db import migrations


def remove_orphans(apps, schema_editor):
    """
    products.0002 stored the owner as a plain integer (default 0) and nothing checked that
    the user existed. The next migration turns that column into a real ForeignKey, which the
    database would refuse if any row still points at a user that doesn't exist (e.g. the
    owner "0" that old rows got). Those rows have no owner, so they are removed here.
    Rows with a valid owner are untouched.
    """
    Product = apps.get_model('products', 'Product')
    User = apps.get_model('users', 'User')
    Product.objects.exclude(user__in=User.objects.values_list('id', flat=True)).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('products', '0002_product_user'),
        ('users', '0004_alter_user_age'),
    ]

    operations = [
        migrations.RunPython(remove_orphans, migrations.RunPython.noop),
    ]
