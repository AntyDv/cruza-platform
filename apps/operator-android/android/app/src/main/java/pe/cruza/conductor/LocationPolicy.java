package pe.cruza.conductor;

/** No delivery to the background queue outside the active permission window. */
final class LocationPolicy {
    private LocationPolicy() {}

    static boolean accepts(boolean visible, long fix, long now, long until, float accuracy) {
        return !visible && now < until && fix < until && fix >= now - 60000L
            && fix <= now + 60000L && accuracy > 0 && accuracy <= 10000;
    }
}
