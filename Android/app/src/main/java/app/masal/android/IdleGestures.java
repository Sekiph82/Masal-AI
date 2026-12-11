package app.masal.android;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Random;

/** Draw the V6 idle clips once per shuffled bag, without adjacent repeats. */
final class IdleGestures {
    private final Random random;
    private final ArrayList<String> bag = new ArrayList<>();
    private int position;
    private String last;

    IdleGestures() { this(new Random()); }
    IdleGestures(Random random) { this.random = random; }

    String next() {
        if (position == bag.size()) {
            bag.clear();
            bag.addAll(Arrays.asList("listening", "smile", "wink"));
            Collections.shuffle(bag, random);
            if (bag.get(0).equals(last)) Collections.swap(bag, 0, 1);
            position = 0;
        }
        last = bag.get(position++);
        return last;
    }
}
