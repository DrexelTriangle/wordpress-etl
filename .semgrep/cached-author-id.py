from Translator.Author import Author


class Matcher:
    def bad(self, name):
        # ruleid: etl-author-id-from-cache
        author_id, dname = self.resolution_cache[name]
        return author_id, dname

    def bad_entry(self, name):
        entry = self.resolution_cache.get(name)
        if not entry:
            return None
        # ruleid: etl-author-id-from-cache
        author_id, dname = entry
        return author_id, dname

    def bad_index(self, name):
        # ruleid: etl-author-id-from-cache
        return self.resolution_cache[name][0]

    def bad_conflict(self):
        for entry in self.conflicts:
            canonical = entry[-1]
            # ruleid: etl-author-id-from-cache
            return Author(canonical.get("id"), canonical.get("display_name"))

    def good(self, name):
        entry = self.resolution_cache.get(name)
        if not entry:
            return None
        # ok: etl-author-id-from-cache
        _, cached_name = entry
        return self.author_lookup.get(cached_name)

    def good_write(self, name, author_id, dname):
        # ok: etl-author-id-from-cache
        self.resolution_cache[name] = (author_id, dname)

    def good_conflict(self, current_id):
        for entry in self.conflicts:
            canonical = entry[-1]
            # ok: etl-author-id-from-cache
            return Author(current_id, canonical.get("display_name"))
