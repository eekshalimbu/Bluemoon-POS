BEGIN;

-- 1. Delete returns belonging to demo sales
DELETE FROM public.returns
WHERE sale_id IN (
    SELECT s.id
        FROM public.sales s
            JOIN public.profiles p ON p.id = s.cashier_id
                WHERE p.email IN (
                        'admin@bluemoon.local',
                                'admin@bookbridge.local',
                                        'staff1@bluemoon.local'
                                            )
                                            );

                                            -- 2. Delete the demo sales
                                            -- sale_items will be deleted automatically because of ON DELETE CASCADE
                                            DELETE FROM public.sales
                                            WHERE cashier_id IN (
                                                SELECT id
                                                    FROM public.profiles
                                                        WHERE email IN (
                                                                'admin@bluemoon.local',
                                                                        'admin@bookbridge.local',
                                                                                'staff1@bluemoon.local'
                                                                                    )
                                                                                    );

                                                                                    COMMIT;