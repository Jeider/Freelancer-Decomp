    def sync_parking_commandants(self, files, backup_root):
        """Publish contacts and parking UI. Rooms are owned by the interior generator."""
        import re
        allowed = {'RPG/ship_parking.ini', 'RPG/parking_contacts.ini', 'Interface/Baseside/parking_p.3db'}
        for name in files:
            if (name not in allowed and
                    not re.fullmatch(r'RPG/parking/[a-z0-9_]+_base\.ini', name) and
                    not re.fullmatch(r'RPG/rm[0-9]{4}_dialog\.ini', name) and
                    not re.fullmatch(r'SCRIPTS/RPG/rm[0-9]{4}/conversation\.thn', name)):
                raise ValueError('Unexpected parking commandant target: ' + name)
            self.data_path(name)
        self._sync_rpg_files('parking_commandants', files, {}, backup_root)

