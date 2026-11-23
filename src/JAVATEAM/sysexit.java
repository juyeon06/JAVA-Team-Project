package JAVATEAM;

import javax.swing.*;

public class sysexit {

    public static void confirmAndExit(JFrame frame, Runnable cleanup) {

        int r = JOptionPane.showConfirmDialog(
                frame,
                "종료하시겠습니까?",
                "프로그램 종료",
                JOptionPane.YES_NO_OPTION,
                JOptionPane.QUESTION_MESSAGE);

        if (r != JOptionPane.YES_OPTION) {
            return;
        }

        if (cleanup != null) {
            cleanup.run();
        }

        frame.dispose();
        System.exit(0);
    }
}
