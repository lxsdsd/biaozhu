from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('data_import', '0002_alter_fileupload_file'),
    ]

    operations = [
        migrations.AddField(
            model_name='fileupload',
            name='checksum',
            field=models.CharField(blank=True, db_index=True, default='', max_length=32),
        ),
    ]
