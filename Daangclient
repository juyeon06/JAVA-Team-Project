package JAVATEAM;
import java.io.IOException;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.regex.*;

/**
 * 당근마켓 검색 (공식 API 없음).
 * 검색 페이지 HTML 안의 JSON(ld+json, __NEXT_DATA__)에서 "이름 + 가격"이 있는 객체를 찾는다.
 * ※ 당근은 봇 차단/구조 변경이 잦아 실패할 수 있고, 실패하면 이유를 예외로 알려준다.
 */
public class Daangnclient {
    private static final Pattern SCRIPT = Pattern.compile(
            "<script[^>]*(?:application/ld\\+json|id=\"__NEXT_DATA__\")[^>]*>(.*?)</script>", Pattern.DOTALL);

    public static List<product> search(String keyword) throws IOException, InterruptedException {
        String url = "https://www.daangn.com/kr/buy-sell/?search="
                + URLEncoder.encode(keyword, StandardCharsets.UTF_8);
        String html = Http.get(url);

        Map<String, product> found = new LinkedHashMap<>();
        Matcher m = SCRIPT.matcher(html);
        boolean anyJson = false;
        while (m.find()) {
            try {
                walk(Minijson.parse(m.group(1).trim()), found);
                anyJson = true;
            } catch (RuntimeException ignore) { /* 이 script는 건너뜀 */ }
        }
        if (!anyJson || found.isEmpty())
            throw new IOException("당근마켓 페이지에서 상품 데이터를 찾지 못했습니다 (봇 차단 또는 페이지 구조 변경)");
        return new ArrayList<>(found.values());
    }

    /** ld+json 의 날짜 필드(ISO 형식)를 epoch 초로 변환. 없으면 0 */
    private static long parseTime(Map<?, ?> m) {
        for (String k : new String[]{"createdAt", "datePosted", "dateCreated", "uploadDate", "publishedAt", "created_at"}) {
            if (m.get(k) instanceof String s) {
                try { return java.time.OffsetDateTime.parse(s).toEpochSecond(); }
                catch (Exception e) {
                    try { return java.time.Instant.parse(s).getEpochSecond(); } catch (Exception ignore) { }
                }
            }
        }
        return 0;
    }

    private static void walk(Object n, Map<String, product> out) {
        if (n instanceof Map<?, ?> m) {
            Object name = m.containsKey("name") ? m.get("name") : m.get("title");
            Object price = m.get("price");
            if (price == null && m.get("offers") instanceof Map<?, ?> o) price = o.get("price");
            if (name instanceof String s && price != null) {
                int p = Minijson.toInt(price);
                if (p > 0) {
                    Object u = m.get("url") != null ? m.get("url") : m.get("href");
                    String link = u instanceof String us ? us : "";
                    if (link.startsWith("/")) link = "https://www.daangn.com" + link;
                    out.putIfAbsent(s + "|" + p + "|" + link,
                            new product(main_filter.DAANGN, s, p, "판매중", link, parseTime(m)));
                }
            }
            for (Object v : m.values()) walk(v, out);
        } else if (n instanceof List<?> l) {
            for (Object v : l) walk(v, out);
        }
    }
}
