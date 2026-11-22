package JAVATEAM;

import java.time.Instant;
import java.time.ZoneId;

public record product(
        String platform,
        String region,
        String name,
        int price,
        String status,
        String url,
        long time) {

    public String dateText() {
        return time > 0
                ? Instant.ofEpochSecond(time)
                        .atZone(ZoneId.systemDefault())
                        .toLocalDate()
                        .toString()
                : "-";
    }
}
