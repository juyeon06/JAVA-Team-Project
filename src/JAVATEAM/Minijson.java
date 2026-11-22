package JAVATEAM;
import java.util.*;

/** 외부 라이브러리 없이 쓰는 아주 작은 JSON 파서 (Map / List / String / Double / Boolean / null) */
public class Minijson {
    private final String s;
    private int i = 0;

    private Minijson(String s) { this.s = s; }

    public static Object parse(String text) { return new Minijson(text).value(); }

    public static int toInt(Object o) {
        if (o instanceof Number n) return (int) Math.round(n.doubleValue());
        if (o instanceof String str) {
            try { return (int) Math.round(Double.parseDouble(str.replace(",", "").trim())); }
            catch (NumberFormatException e) { return 0; }
        }
        return 0;
    }

    public static long toLong(Object o) {
        if (o instanceof Number n) return n.longValue();
        if (o instanceof String str) {
            try { return Long.parseLong(str.trim()); } catch (NumberFormatException e) { return 0; }
        }
        return 0;
    }

    private void ws() { while (i < s.length() && Character.isWhitespace(s.charAt(i))) i++; }

    private Object value() {
        ws();
        char c = s.charAt(i);
        if (c == '{') return obj();
        if (c == '[') return arr();
        if (c == '"') return str();
        return lit();
    }

    private Map<String, Object> obj() {
        Map<String, Object> m = new LinkedHashMap<>();
        i++; ws();
        if (s.charAt(i) == '}') { i++; return m; }
        while (true) {
            ws();
            String k = str();
            ws(); i++;                       // ':'
            m.put(k, value());
            ws();
            if (s.charAt(i++) == '}') break; // ',' 이면 계속
        }
        return m;
    }

    private List<Object> arr() {
        List<Object> l = new ArrayList<>();
        i++; ws();
        if (s.charAt(i) == ']') { i++; return l; }
        while (true) {
            l.add(value());
            ws();
            if (s.charAt(i++) == ']') break;
        }
        return l;
    }

    private String str() {
        StringBuilder sb = new StringBuilder();
        i++; // 여는 따옴표
        while (true) {
            char c = s.charAt(i++);
            if (c == '"') break;
            if (c == '\\') {
                char e = s.charAt(i++);
                switch (e) {
                    case 'n' -> sb.append('\n');
                    case 't' -> sb.append('\t');
                    case 'r' -> sb.append('\r');
                    case 'b' -> sb.append('\b');
                    case 'f' -> sb.append('\f');
                    case 'u' -> { sb.append((char) Integer.parseInt(s.substring(i, i + 4), 16)); i += 4; }
                    default -> sb.append(e);   // \" \\ \/
                }
            } else sb.append(c);
        }
        return sb.toString();
    }

    private Object lit() {
        int st = i;
        while (i < s.length() && ",]}".indexOf(s.charAt(i)) < 0 && !Character.isWhitespace(s.charAt(i))) i++;
        String t = s.substring(st, i);
        if (t.equals("true")) return Boolean.TRUE;
        if (t.equals("false")) return Boolean.FALSE;
        if (t.equals("null")) return null;
        try { return Double.parseDouble(t); } catch (NumberFormatException e) { return t; }
    }
}
