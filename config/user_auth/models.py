from django.db import models

class Auth(models.Model):
    user_id = models.AutoField(primary_key=True)
    badge_no = models.CharField(max_length=50, unique=True)
    password = models.CharField(max_length=255)
    employee_name = models.CharField(max_length=100)
    employee_position = models.CharField(max_length=100)
    employee_departement = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "auth"
        
    @property
    def is_authenticated(self):
        return True