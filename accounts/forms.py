from django.contrib.auth.forms import AuthenticationForm


class LoginForm(AuthenticationForm):
    """F-12 : connexion par e-mail."""

    # B-11 : le message de Django annonce un identifiant sensible à la casse, ce qui est faux depuis B-02.
    error_messages = AuthenticationForm.error_messages | {
        "invalid_login": "Adresse e-mail ou mot de passe incorrect. Le mot de passe tient compte des majuscules."
    }
