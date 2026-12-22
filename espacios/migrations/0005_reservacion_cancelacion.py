from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('espacios', '0004_reservacion_cliente_total'),
    ]

    operations = [
        migrations.AddField(
            model_name='reservacion',
            name='cancelada_en',
            field=models.DateTimeField(blank=True, null=True, verbose_name='cancelada en'),
        ),
        migrations.AddField(
            model_name='reservacion',
            name='reembolso',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True, verbose_name='reembolso simulado (MXN)'),
        ),
    ]