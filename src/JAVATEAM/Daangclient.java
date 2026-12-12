package JAVATEAM;

import java.io.IOException;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.regex.*;

public class Daangnclient {

    private static final Pattern SCRIPT = Pattern.compile(
            "<script[^>]*(?:application/ld\\+json|id=\"__NEXT_DATA__\")[^>]*>(.*?)</script>",
            Pattern.DOTALL);

    public static List<product> search(String keyword)
            throws IOException, InterruptedException {

        String url =
                "https://www.daangn.com/kr/buy-sell/?search="
                + URLEncoder.encode(keyword, StandardCharsets.UTF_8);

        String html = Http.get(url);

        Map<String, product> found = new LinkedHashMap<>();

        Matcher matcher = SCRIPT.matcher(html);

        boolean anyJson = false;

        while (matcher.find()) {
            try {
                walk(
                        Minijson.parse(matcher.group(1).trim()),
                        found
                );
                anyJson = true;
            } catch (RuntimeException ignore) {
            }
        }

        if (!anyJson || found.isEmpty()) {
            throw new IOException(
                    "당근마켓 페이지에서 상품 데이터를 찾지 못했습니다."
            );
        }

        return new ArrayList<>(found.values());
    }

    private static long parseTime(Map<?, ?> m) {

        String[] keys = {
                "createdAt",
                "datePosted",
                "dateCreated",
                "uploadDate",
                "publishedAt",
                "created_at"
        };

        for (String k : keys) {

            if (m.get(k) instanceof String s) {

                try {
                    return java.time.OffsetDateTime
                            .parse(s)
                            .toEpochSecond();
                } catch (Exception e) {

                    try {
                        return java.time.Instant
                                .parse(s)
                                .getEpochSecond();
                    } catch (Exception ignore) {
                    }

                }
            }
        }

        return 0;
    }

    private static void walk(
            Object n,
            Map<String, product> out) {

        if (n instanceof Map<?, ?> m) {

            Object name =
                    m.containsKey("name")
                            ? m.get("name")
                            : m.get("title");

            Object price = m.get("price");

            if (price == null
                    && m.get("offers") instanceof Map<?, ?> o) {
                price = o.get("price");
            }

            if (name instanceof String s
                    && price != null) {

                int p = Minijson.toInt(price);

                if (p > 0) {

                    Object u =
                            m.get("url") != null
                                    ? m.get("url")
                                    : m.get("href");

                    String link =
                            u instanceof String us
                                    ? us
                                    : "";

                    if (link.startsWith("/")) {
                        link = "https://www.daangn.com" + link;
                    }

                    String region = "지역정보없음";

                    Object r = m.get("region");
                    if (r == null) r = m.get("townName");
                    if (r == null) r = m.get("address");

                    if (r instanceof String rs
                            && !rs.isBlank()) {
                        region = rs;
                    }

                    out.putIfAbsent(
                            s + "|" + p + "|" + link,
                            new product(
                                    "당근마켓",
                                    region,
                                    s,
                                    p,
                                    "판매중",
                                    link,
                                    parseTime(m)
                            )
                    );
                }
            }

            for (Object v : m.values()) {
                walk(v, out);
            }

        } else if (n instanceof List<?> l) {

            for (Object v : l) {
                walk(v, out);
            }
        }
    }
}
