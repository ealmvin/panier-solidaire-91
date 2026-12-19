from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models import Q


class Role(models.TextChoices):
    MERCHANT = "MERCHANT", "Commerce"
    CHARITY = "CHARITY", "Association"
    COORDINATOR = "COORDINATOR", "Coordination"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("L'adresse e-mail est obligatoire.")
        user = self.model(email=self.normalize_email(email).lower(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def get_by_natural_key(self, username):
        # B-02 : les smartphones mettent souvent une majuscule à la première lettre de l'e-mail.
        return self.get(**{f"{self.model.USERNAME_FIELD}__iexact": username})

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("role", Role.COORDINATOR)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    """Personne qui se connecte, rattachée à une seule structure (sauf la coordination)."""

    username = None
    email = models.EmailField("adresse e-mail", unique=True)
    role = models.CharField("profil", max_length=20, choices=Role.choices)
    organization = models.ForeignKey(
        "organizations.Organization",
        verbose_name="structure",
        on_delete=models.PROTECT,
        related_name="members",
        null=True,
        blank=True,
    )
    phone = models.CharField("téléphone professionnel", max_length=20, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        verbose_name = "utilisateur"
        constraints = [
            # Une seule structure par utilisateur, aucune pour la coordination (P3, §3.4).
            models.CheckConstraint(
                name="user_organization_iff_not_coordinator",
                condition=(Q(role=Role.COORDINATOR) & Q(organization__isnull=True))
                | (~Q(role=Role.COORDINATOR) & Q(organization__isnull=False)),
            ),
        ]

    def __str__(self):
        return self.email
