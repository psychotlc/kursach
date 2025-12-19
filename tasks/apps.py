from django.apps import AppConfig

class TasksConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'tasks'
    def ready(self):
        """
        Важно! Сигналы подключаются только при вызове ready()
        """
        import tasks.signals  # Импортируем сигналы


    