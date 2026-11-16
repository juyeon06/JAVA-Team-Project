package JAVATEAM;


import java.io.IOException;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.*;


public class BunjangClient {


    public static List<product> search(String keyword) throws IOException, InterruptedException {


        String url =
                "https://api.bunjang.co.kr/api/1/find_v2.json?q="
                + URLEncoder.encode(keyword, StandardCharsets.UTF_8)
                + "&order=score&page=0&n=100&req_ref=search&stat_device=w&stat_category_required=1";


        Object root;


        try {
            root = Minijson.parse(Http.get(url));
        } catch (RuntimeException e) {
            throw new IOException("번개장터 응답을 해석하지 못했습니다.");
        }


        List<product> out = new ArrayList<>();


        if (root instanceof Map<?, ?> m &&
            m.get("list") instanceof List<?> list) {


            for (Object o : list) {


                if (!(o instanceof Map<?, ?> it))
                    continue;


                Object name = it.get("name");
                int price = Minijson.toInt(it.get("price"));
                Object pid = it.get("pid");


                if (!(name instanceof String) || price <= 0 || pid == null)
                    continue;


                String id =
                        (pid instanceof Double d)
                                ? String.valueOf(d.longValue())
                                : String.valueOf(pid);


                out.add(
                        new product(
                                main_filter.BUNJANG,
                                (String) name,
                                price,
                                "판매중",
                                "https://m.bunjang.co.kr/products/" + id,
                                Minijson.toLong(it.get("update_time"))
                        )
                );
            }
        }


        return out;
    }
}
