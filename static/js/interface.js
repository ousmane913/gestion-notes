document.addEventListener('DOMContentLoaded', () => {
    const boutonMenu = document.querySelector('.menu-mobile');
    const navigation = document.querySelector('#navigation-principale');

    if (boutonMenu && navigation) {
        boutonMenu.addEventListener('click', () => {
            const ouvert = navigation.classList.toggle('menu-ouvert');
            boutonMenu.setAttribute('aria-expanded', String(ouvert));
            boutonMenu.setAttribute('aria-label', ouvert ? 'Fermer le menu' : 'Ouvrir le menu');
            document.body.classList.toggle('menu-ouvert', ouvert);
        });

        navigation.querySelectorAll('a').forEach(lien => {
            lien.addEventListener('click', () => {
                navigation.classList.remove('menu-ouvert');
                boutonMenu.setAttribute('aria-expanded', 'false');
                boutonMenu.setAttribute('aria-label', 'Ouvrir le menu');
                document.body.classList.remove('menu-ouvert');
            });
        });

        document.addEventListener('click', event => {
            if (navigation.classList.contains('menu-ouvert')
                && !navigation.contains(event.target)
                && !boutonMenu.contains(event.target)) {
                navigation.classList.remove('menu-ouvert');
                boutonMenu.setAttribute('aria-expanded', 'false');
                boutonMenu.setAttribute('aria-label', 'Ouvrir le menu');
                document.body.classList.remove('menu-ouvert');
            }
        });

        document.addEventListener('keydown', event => {
            if (event.key === 'Escape' && navigation.classList.contains('menu-ouvert')) {
                navigation.classList.remove('menu-ouvert');
                boutonMenu.setAttribute('aria-expanded', 'false');
                boutonMenu.setAttribute('aria-label', 'Ouvrir le menu');
                document.body.classList.remove('menu-ouvert');
                boutonMenu.focus();
            }
        });
    }

    document.querySelectorAll('[data-print]').forEach(bouton => {
        bouton.addEventListener('click', () => window.print());
    });

    document.querySelectorAll('[data-confirmer]').forEach(formulaire => {
        const confirmer = event => {
            if (!window.confirm(formulaire.dataset.confirmer)) {
                event.preventDefault();
            }
        };

        if (formulaire.matches('form')) {
            formulaire.addEventListener('submit', confirmer);
        } else {
            formulaire.addEventListener('click', confirmer);
        }
    });

    document.querySelectorAll('input, select').forEach(champ => {
        champ.addEventListener('invalid', () => champ.classList.add('champ-invalide'));
    });
});
